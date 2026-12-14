#!/usr/bin/env python3
"""Prepare a backed-up, accountless native CWA setup on a USB-mounted Kobo.

Standard library only. Run on the computer, never on the Kobo. See README.md.
No files are installed unless --apply is supplied.
"""
import argparse
import base64
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
from urllib.parse import urlsplit
import uuid

FIRMWARE = '4.46.23852'
MODEL = '00000000-0000-0000-0000-000000000393'
# This is a public, shared factory-demo identity embedded in this model's firmware.
FACTORY_USER = '490661bd-1aaa-4ffe-8680-b0a51f103ad8'
LOCAL_EMAIL = 'reader@cwa.local'
FILES = ('KoboReader.sqlite', 'Kobo/Kobo eReader.conf')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def endpoint_parts(value):
    value = value.strip().rstrip('/')
    parsed = urlsplit(value)
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or not re.fullmatch(r'/kobo/[A-Za-z0-9_-]+', parsed.path)):
        raise ValueError('Use the complete root-level CWA URL: http[s]://host[:port]/kobo/YOUR_TOKEN')
    # Check the port as well; urlsplit deliberately validates it lazily.
    _ = parsed.port
    return value, f'{parsed.scheme}://{parsed.netloc}'


def update_config(raw, endpoint):
    endpoint, origin = endpoint_parts(endpoint)
    newline = '\r\n' if b'\r\n' in raw else '\n'
    text = raw.decode('utf-8').replace('\r\n', '\n')
    sections = {
        'ApplicationPreferences': {'SideloadedMode': 'false'},
        'OneStoreServices': {'api_endpoint': endpoint, 'oauth_host': endpoint + '/oauth',
                             'reading_services_host': origin},
    }
    for name, entries in sections.items():
        pattern = r'(?ms)^\[' + re.escape(name) + r'\]\n(.*?)(?=^\[|\Z)'
        matches = list(re.finditer(pattern, text))
        if len(matches) > 1:
            raise ValueError('Duplicate configuration section: ' + name)
        if not matches:
            text = text.rstrip('\n') + '\n\n[' + name + ']\n'
            match = re.search(pattern, text)
        else:
            match = matches[0]
        body = match.group(1)
        for key, value in entries.items():
            key_pattern = r'(?m)^' + re.escape(key) + r'=.*$'
            if len(re.findall(key_pattern, body)) > 1:
                raise ValueError('Duplicate configuration key: ' + key)
            if re.search(key_pattern, body):
                body = re.sub(key_pattern, lambda _: key + '=' + value, body)
            else:
                body = body.rstrip('\n') + '\n' + key + '=' + value + '\n\n'
        text = text[:match.start(1)] + body + text[match.end(1):]
    return text.replace('\n', newline).encode('utf-8')


def local_token(subject):
    def encode(value):
        return base64.urlsafe_b64encode(json.dumps(value, separators=(',', ':')).encode()).decode().rstrip('=')
    return encode({'alg': 'none', 'typ': 'JWT'}) + '.' + encode({'sub': subject, 'exp': 4102444800}) + '.'


def assert_no_pending_wal(database):
    wal = Path(str(database) + '-wal')
    if wal.exists() and wal.stat().st_size:
        raise ValueError('Nonempty SQLite WAL found. Close database editors cleanly and retry; do not delete the WAL.')


def prepare(kobo, output, endpoint, apply=False, storefront=None):
    endpoint, _ = endpoint_parts(endpoint)
    if storefront is not None and not re.fullmatch(r'[A-Za-z]{2}', storefront):
        raise ValueError('Storefront must be a two-letter code, such as US, CA or GB.')
    kobo = kobo.resolve(strict=True)
    source = kobo / '.kobo'
    database = source / FILES[0]
    for name in (*FILES, 'version'):
        if not (source / name).is_file():
            raise ValueError('Missing Kobo file: ' + name)
    version = (source / 'version').read_text(encoding='utf-8').strip().split(',')
    if len(version) < 3 or version[2] != FIRMWARE or version[-1] != MODEL:
        raise ValueError('This helper supports only Clara Colour firmware ' + FIRMWARE + '. No device files changed.')
    if kobo == output.resolve() or kobo in output.resolve().parents:
        raise ValueError('Put the backup/output folder on the computer, outside the Kobo.')
    assert_no_pending_wal(database)
    before = {name: digest(source / name) for name in FILES}
    # immutable avoids creating WAL/SHM files while inspecting the USB device.
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro&immutable=1', uri=True)) as check:
        if check.execute('pragma integrity_check').fetchall() != [('ok',)]:
            raise ValueError('Source database failed its integrity check.')
        columns = {row[1] for row in check.execute('pragma table_info(user)')}
        required = {'UserID', 'UserKey', 'UserDisplayName', 'UserEmail', 'IsOneStoreAccount',
                    'IsLibraryMigrated', 'Storefront', 'KoboAccessToken', 'KoboAccessTokenExpiry'}
        if not required <= columns:
            raise ValueError('Unexpected user-table schema.')
        rows = check.execute('select UserID, UserEmail, Storefront from user').fetchall()
    local = [row for row in rows if row[1] == LOCAL_EMAIL]
    unknown = [row for row in rows if row[0] != FACTORY_USER and row[1] != LOCAL_EMAIL]
    if unknown or len(local) > 1:
        raise ValueError('Existing non-demo account found. This guide does not migrate real Kobo accounts.')
    if any(row[0] == FACTORY_USER for row in local):
        raise ValueError('The factory demo row was relabelled as a local user. Restore its original backup first.')
    existing_storefront = next((row[2] for row in rows if isinstance(row[2], str)
                               and re.fullmatch(r'[A-Za-z]{2}', row[2])), None)
    storefront = (storefront or existing_storefront or 'US').upper()
    output.mkdir(parents=True, exist_ok=False)
    restore = output / 'restore/.kobo'
    prepared = output / 'install/.kobo'
    for folder in (restore / 'Kobo', prepared / 'Kobo'):
        folder.mkdir(parents=True)
    for name in FILES:
        shutil.copy2(source / name, restore / name)
        shutil.copy2(source / name, prepared / name)
    # A second hash check catches external edits during the snapshot.
    if any(digest(source / name) != before[name] or digest(restore / name) != before[name] for name in FILES):
        raise ValueError('Device files changed while preparing. No installation performed.')
    local_id = local[0][0] if local else str(uuid.uuid4())
    with sqlite3.connect(prepared / FILES[0]) as connection:
        if not local:
            connection.execute('''INSERT INTO user
                (UserID, UserKey, UserDisplayName, UserEmail, IsOneStoreAccount,
                 IsLibraryMigrated, Storefront, KoboAccessToken, KoboAccessTokenExpiry)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                (local_id, str(uuid.uuid4()), 'CWA Local Reader', LOCAL_EMAIL, 'true', 'true', storefront,
                 local_token(local_id), '2099-12-31T23:59:59.0000000Z'))
        connection.commit()
        if connection.execute('pragma integrity_check').fetchall() != [('ok',)]:
            raise ValueError('Prepared database failed its integrity check.')
    # sqlite3's context manager commits but does not close; close before copying on Windows.
    connection.close()
    (prepared / FILES[1]).write_bytes(update_config((restore / FILES[1]).read_bytes(), endpoint))
    manifest = {'tested_firmware': FIRMWARE, 'local_user_id': local_id,
                'created_utc': datetime.now(timezone.utc).isoformat(),
                'original_sha256': before,
                'prepared_sha256': {name: digest(prepared / name) for name in FILES}}
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    if apply:
        install_pair(source, prepared, restore, before)
    return output


def install_pair(destination, prepared, restore, expected):
    """Refuse changed inputs and attempt paired rollback after an interrupted write."""
    assert_no_pending_wal(destination / FILES[0])
    if any(digest(destination / name) != expected[name] for name in FILES):
        raise ValueError('Device files changed after backup. Installation cancelled.')
    # Close/clean up an empty journal before replacing the main database.
    connection = sqlite3.connect((destination / FILES[0]).as_uri() + '?mode=rw', uri=True, timeout=1)
    try:
        checkpoint = connection.execute('pragma wal_checkpoint(TRUNCATE)').fetchone()
        if checkpoint[0] not in (0,):
            raise ValueError('SQLite checkpoint is busy. Close database editors and retry.')
    finally:
        connection.close()
    installed = False
    owned_temporaries = []
    try:
        for name in FILES:
            installed = True
            # Write a sibling file fully, then replace that one file atomically.
            target = destination / name
            temporary = target.with_name(target.name + '.cwa-new')
            with temporary.open('xb') as stream:
                owned_temporaries.append(temporary)
                stream.write((prepared / name).read_bytes())
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
            if digest(target) != digest(prepared / name):
                raise OSError('Installed-file verification failed: ' + name)
    except Exception as error:
        if installed:
            try:
                for name in FILES:
                    shutil.copy2(restore / name, destination / name)
            except Exception as rollback_error:
                raise RuntimeError('Installation and rollback failed. Restore BOTH files from ' + str(restore)) from rollback_error
        raise RuntimeError('Installation failed; original files restored. Backup: ' + str(restore)) from error
    finally:
        for temporary in owned_temporaries:
            if temporary.exists():
                temporary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kobo', type=Path, required=True, help='USB drive root, e.g. D:\\ or /media/KOBOeReader')
    parser.add_argument('--api-endpoint', required=True, help='Your private CWA URL ending /kobo/TOKEN')
    parser.add_argument('--output', type=Path, required=True, help='A NEW folder on the computer for backup and prepared files')
    parser.add_argument('--apply', action='store_true', help='Also install the prepared pair onto the USB device')
    parser.add_argument('--storefront', help='Two-letter storefront for a NEW local user; default: existing reader value, then US')
    args = parser.parse_args()
    try:
        result = prepare(args.kobo, args.output, args.api_endpoint, args.apply, args.storefront)
    except (OSError, ValueError, sqlite3.Error, RuntimeError) as error:
        parser.exit(1, 'Stopped: ' + str(error) + '\n')
    print('Installed and verified.' if args.apply else 'Prepared only; device files unchanged.')
    print('Backup and prepared files:', result.resolve())
    print('Keep this folder private. Safely eject, unplug and restart before testing native Sync.')


if __name__ == '__main__':
    main()
