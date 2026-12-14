# What was observed, and what remains untested

## Successful device change

The working installation was performed over USB by preparing a database/configuration pair from the reader's own files, verifying the copies, installing both and restarting. The owner then reported that the setup appeared to be working perfectly.

The original database passed `integrity_check`. All **33 existing tables** were compared before installation; only an additional `user` row was introduced. The factory row, opaque fields and all other tables were preserved. The configuration change set was exactly four keys: `SideloadedMode`, `api_endpoint`, `oauth_host`, and `reading_services_host`.

No real Kobo account was registered. No Kobo firmware binary was patched for the accountless-sync change. CWA's existing sync token was used, with proxy-to-Kobo disabled and its external port set to the exposed service's port. Its initialization endpoint was reached over Tailscale and returned the appropriate service host for images, OAuth and reading services.

## Matching-firmware observations

Static analysis used `libnickel.so.1.0.0` from the official Clara Colour **4.46.23852** package. Addresses below refer only to that binary; they are evidence locations, **not patch instructions**.

| Location | Observation |
| --- | --- |
| `ChooseSetupTypeController::isStepComplete`, `0x00d5438c` | Calls `0x00a88d90`, which delegates to `0x00a88b48`; the latter returns true when it finds a non-bundled user. Sideloaded/demo checks also affect completion. |
| `User::isBundledBookUser`, `0x00a7fac8` | Delegates to `User::isBundledUserId`. |
| File offset `0x013c3800` | Contains the public factory demo UUID `490661bd-1aaa-4ffe-8680-b0a51f103ad8`. |
| `UpgradeOAuthTokenCommand::populateQueue`, `0x008d3a60` | Skips its discovery/upgrade path when an access token exists and its parsed expiry is valid and later than current UTC. |

These observations explain why changing account flags on the demo row was insufficient and why a separate local row plus a future-dated local token was tried. The on-device result supports this combination; it does not prove every authentication path behaves identically on other releases.

## Local identity

The helper uses the same field pattern as the successful device change:

| Field | Value |
| --- | --- |
| `UserID` | Generated UUID, different from the factory demo ID |
| `UserKey` | Another generated UUID |
| `UserDisplayName` | `CWA Local Reader` |
| `UserEmail` | `reader@cwa.local`, a local marker |
| `IsOneStoreAccount` | Text `true` |
| `IsLibraryMigrated` | Text `true` |
| `Storefront` | `CA` |
| `KoboAccessToken` | Unsigned local JWT with `sub` equal to the generated ID and `exp=4102444800` |
| `KoboAccessTokenExpiry` | `2099-12-31T23:59:59.0000000Z` |
| Other fields | Schema defaults; legacy auth fields and device ID left unset |

The local JWT is a compatibility placeholder. It cannot authenticate to Kobo and is not the credential granting access to CWA; CWA's private URL token provides that access. Keep Kobo proxying disabled.

Independent [Kobo Shelf notes](https://tangled.org/darksailor.dev/kobo-shelf/blob/main/docs/README.md) describe related local-account/OAuth experiments on other 4.x firmware. This guide's successful CWA combination was separately tested; the two servers' authentication details are not interchangeable.

## Validation of the published helper

The hardware change preceded this reusable Python wrapper. Tests cover preservation of existing opaque SQLite text, reading rows and configuration values; preparation without device writes; successful paired installation; repeated use without adding duplicate local users; refusal of other firmware, nonempty WAL and existing real accounts; and rollback after a simulated second-file write failure.

The helper can also be checked against a **private copy** of the original device database/configuration. Never commit that fixture. Run the published synthetic tests with:

```sh
python -m unittest discover -s tests -v
```

## Not established

- Compatibility with other models, firmware 6.x, future CWA releases or reverse proxies mounted under a URL subpath.
- Long-term token/session renewal behavior beyond the local future-expiry workaround.
- Battery cost and sleep/wake reconnection performance.
- Seamless annotation, notebook or reading-position synchronization between Nickel and KOReader.
- Independence from every Kobo network endpoint. This is an accountless CWA sync setup, not proof that the entire stock firmware is offline/private by design.
