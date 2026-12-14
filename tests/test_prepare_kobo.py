import importlib.util
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('prepare_kobo', Path(__file__).parents[1] / 'tools/prepare_kobo.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
ENDPOINT = 'http://100.64.0.10/kobo/example_test_token'
CONFIG = b'[ApplicationPreferences]\r\nSideloadedMode=true\r\nQtValue=@Variant(\\0\\xff)\r\n\r\n[OneStoreServices]\r\noauth_host=https://oauth.kobo.com\r\nreading_services_host=https://readingservices.kobo.com\r\n\r\n[FeatureSettings]\r\nExcludeSyncFolders=(\\\\.(?!kobo|adobe).+)\r\n'


class PrepareTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.kobo = self.base / 'USB'
        root = self.kobo / '.kobo'
        (root / 'Kobo').mkdir(parents=True)
        (root / 'version').write_text('TEST,TEST,' + module.FIRMWARE + ',4.9.77,' + module.MODEL)
        (root / module.FILES[1]).write_bytes(CONFIG)
        connection = sqlite3.connect(root / module.FILES[0])
        connection.executescript('''CREATE TABLE user (
            UserID TEXT PRIMARY KEY, UserKey TEXT NOT NULL, UserDisplayName TEXT, UserEmail TEXT,
            IsOneStoreAccount TEXT, IsLibraryMigrated TEXT, Storefront TEXT,
            KoboAccessToken TEXT, KoboAccessTokenExpiry TEXT, Loyalty BLOB);
            CREATE TABLE content (id TEXT PRIMARY KEY, progress REAL);
            INSERT INTO content VALUES ('test-book', 0.37);''')
        connection.execute('INSERT INTO user(UserID,UserKey,UserDisplayName,IsOneStoreAccount,Loyalty) VALUES (?,?,?,?,cast(? as text))',
                           (module.FACTORY_USER, 'factory-key', 'factory-demo', 'false', b'\xff\x80opaque'))
        connection.commit()
        connection.close()
        self.original = {name: (root / name).read_bytes() for name in module.FILES}

    def tearDown(self):
        self.temp.cleanup()

    def test_preparation_preserves_source_and_opaque_factory_data(self):
        output = module.prepare(self.kobo, self.base / 'prepared', ENDPOINT)
        for name in module.FILES:
            self.assertEqual(self.original[name], (self.kobo / '.kobo' / name).read_bytes())
            self.assertEqual(self.original[name], (output / 'restore/.kobo' / name).read_bytes())
        c = sqlite3.connect(output / 'install/.kobo/KoboReader.sqlite')
        c.text_factory = bytes
        self.assertEqual(2, c.execute('select count(*) from user').fetchone()[0])
        self.assertEqual(b'\xff\x80opaque', c.execute('select Loyalty from user where UserID=?', (module.FACTORY_USER,)).fetchone()[0])
        self.assertEqual([('test-book'.encode(), 0.37)], c.execute('select * from content').fetchall())
        c.close()

    def test_apply_installs_matched_files_and_backup(self):
        output = module.prepare(self.kobo, self.base / 'prepared', ENDPOINT, apply=True)
        for name in module.FILES:
            self.assertEqual((output / 'install/.kobo' / name).read_bytes(), (self.kobo / '.kobo' / name).read_bytes())
        config = (self.kobo / '.kobo' / module.FILES[1]).read_bytes()
        self.assertIn(b'SideloadedMode=false\r\n', config)
        self.assertIn(b'api_endpoint=' + ENDPOINT.encode(), config)
        self.assertIn(b'QtValue=@Variant(\\0\\xff)', config)
        self.assertIn(b'ExcludeSyncFolders=(\\\\.(?!kobo|adobe).+)', config)
        self.assertNotIn(b'\n', config.replace(b'\r\n', b''))

    def test_storefront_preservation_override_and_default(self):
        def new_storefront(output):
            with sqlite3.connect(output / 'install/.kobo/KoboReader.sqlite') as connection:
                result = connection.execute('select Storefront from user where UserEmail=?', (module.LOCAL_EMAIL,)).fetchone()[0]
            connection.close()
            return result
        default = module.prepare(self.kobo, self.base / 'default', ENDPOINT)
        self.assertEqual('US', new_storefront(default))
        with sqlite3.connect(self.kobo / '.kobo/KoboReader.sqlite') as connection:
            connection.execute('update user set Storefront=? where UserID=?', ('GB', module.FACTORY_USER))
        connection.close()
        preserved = module.prepare(self.kobo, self.base / 'preserved', ENDPOINT)
        self.assertEqual('GB', new_storefront(preserved))
        override = module.prepare(self.kobo, self.base / 'override', ENDPOINT, storefront='fr')
        self.assertEqual('FR', new_storefront(override))
        with self.assertRaises(ValueError):
            module.prepare(self.kobo, self.base / 'invalid', ENDPOINT, storefront='Canada')

    def test_repeated_application_reuses_local_user(self):
        module.prepare(self.kobo, self.base / 'first', ENDPOINT, apply=True)
        module.prepare(self.kobo, self.base / 'second', ENDPOINT, apply=True)
        c = sqlite3.connect(self.kobo / '.kobo/KoboReader.sqlite')
        self.assertEqual(2, c.execute('select count(*) from user').fetchone()[0])
        c.close()

    def test_refuses_other_firmware_before_creating_output(self):
        (self.kobo / '.kobo/version').write_text('TEST,TEST,6.0.0,' + module.MODEL)
        with self.assertRaises(ValueError):
            module.prepare(self.kobo, self.base / 'prepared', ENDPOINT, apply=True)
        self.assertFalse((self.base / 'prepared').exists())

    def test_refuses_nonempty_wal_and_existing_real_account(self):
        wal = self.kobo / '.kobo/KoboReader.sqlite-wal'
        wal.write_bytes(b'pending changes')
        with self.assertRaises(ValueError):
            module.prepare(self.kobo, self.base / 'prepared', ENDPOINT, apply=True)
        wal.unlink()
        c = sqlite3.connect(self.kobo / '.kobo/KoboReader.sqlite')
        c.execute('INSERT INTO user(UserID,UserKey) VALUES (?,?)', ('existing-account', 'key'))
        c.commit(); c.close()
        with self.assertRaises(ValueError):
            module.prepare(self.kobo, self.base / 'prepared', ENDPOINT, apply=True)

    def test_restore_after_second_file_write_fails(self):
        replace = module.os.replace
        calls = []
        def fail_second(source, destination):
            calls.append(destination)
            if len(calls) == 2:
                raise OSError('simulated USB write failure')
            return replace(source, destination)
        with patch.object(module.os, 'replace', side_effect=fail_second):
            with self.assertRaises(RuntimeError):
                module.prepare(self.kobo, self.base / 'prepared', ENDPOINT, apply=True)
        for name in module.FILES:
            self.assertEqual(self.original[name], (self.kobo / '.kobo' / name).read_bytes())
        self.assertFalse(list((self.kobo / '.kobo').rglob('*.cwa-new')))

    def test_refuses_backup_on_device_and_invalid_endpoint(self):
        with self.assertRaises(ValueError):
            module.prepare(self.kobo, self.kobo / 'backup', ENDPOINT)
        for bad in ('http://host', 'http://user:password@host/kobo/token', 'http://host/kobo/token?x=1'):
            with self.assertRaises(ValueError): module.endpoint_parts(bad)


if __name__ == '__main__':
    unittest.main()
