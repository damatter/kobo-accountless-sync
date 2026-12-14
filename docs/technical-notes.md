# How accountless native sync works

## Account and configuration changes

The setup creates a local reader identity in `KoboReader.sqlite` and directs native sync to a CWA user's private sync URL. No Kobo account registration is required. The existing factory user and book/reading tables are preserved.

The configuration change set is four keys: `SideloadedMode`, `api_endpoint`, `oauth_host`, and `reading_services_host`. The generated database and configuration form a matching pair and should be installed or restored together.

CWA must supply local authentication responses with proxy-to-Kobo disabled. Its externally advertised scheme, host and port must be reachable from the reader, so initialization can return usable image, OAuth and reading-service URLs. The network transport and CWA deployment method do not change the local-account mechanism.

## Matching-firmware observations

Static analysis used `libnickel.so.1.0.0` from the official Clara Colour **4.46.23852** package. Addresses below refer only to that binary; they are evidence locations, **not patch instructions**.

| Location | Observation |
| --- | --- |
| `ChooseSetupTypeController::isStepComplete`, `0x00d5438c` | Calls `0x00a88d90`, which delegates to `0x00a88b48`; the latter returns true when it finds a non-bundled user. Sideloaded/demo checks also affect completion. |
| `User::isBundledBookUser`, `0x00a7fac8` | Delegates to `User::isBundledUserId`. |
| File offset `0x013c3800` | Contains the public factory demo UUID `490661bd-1aaa-4ffe-8680-b0a51f103ad8`. |
| `UpgradeOAuthTokenCommand::populateQueue`, `0x008d3a60` | Skips its discovery/upgrade path when an access token exists and its parsed expiry is valid and later than current UTC. |

These checks explain why changing account flags on a demo row is insufficient. A separate local row satisfies the non-bundled-user check, while a local token with a future expiry avoids the OAuth upgrade path on this firmware. Other firmware can implement different checks.

## Local identity

The helper creates the following fields for a new local identity:

| Field | Value |
| --- | --- |
| `UserID` | Generated UUID, different from the factory demo ID |
| `UserKey` | Another generated UUID |
| `UserDisplayName` | `CWA Local Reader` |
| `UserEmail` | `reader@cwa.local`, a local marker |
| `IsOneStoreAccount` | Text `true` |
| `IsLibraryMigrated` | Text `true` |
| `Storefront` | Copied from the reader when available; otherwise `US`, or the `--storefront` override |
| `KoboAccessToken` | Unsigned local JWT with `sub` equal to the generated ID and `exp=4102444800` |
| `KoboAccessTokenExpiry` | `2099-12-31T23:59:59.0000000Z` |
| Other fields | Schema defaults; legacy auth fields and device ID left unset |

The local JWT is a compatibility placeholder. It cannot authenticate to Kobo and is not the credential granting access to CWA; CWA's private URL token provides that access. Keep Kobo proxying disabled.

Independent [Kobo Shelf notes](https://tangled.org/darksailor.dev/kobo-shelf/blob/main/docs/README.md) describe related local-account/OAuth behavior on other 4.x firmware. Server-specific authentication details are not interchangeable.

## Validation of the published helper

Automated tests cover preservation of existing opaque SQLite text, reading rows and configuration values; preparation without device writes; successful paired installation; repeated use without adding duplicate local users; refusal of other firmware, nonempty WAL and existing real accounts; and rollback after a simulated second-file write failure.

Run the synthetic tests with:

```sh
python -m unittest discover -s tests -v
```

## Not established

- Compatibility with other models, firmware 6.x, future CWA releases or reverse proxies mounted under a URL subpath.
- Long-term token/session renewal behavior beyond the local future-expiry workaround.
- Battery cost and sleep/wake reconnection performance.
- Seamless annotation, notebook or reading-position synchronization between Nickel and KOReader.
- Independence from every Kobo network endpoint. This is an accountless CWA sync setup, not proof that the entire stock firmware is offline/private by design.
