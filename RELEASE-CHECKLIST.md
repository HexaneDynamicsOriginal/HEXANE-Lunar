# Lunar and Synapse release checklist

Review snapshot for Lunar v2026.12.29 and Synapse v1.0-rc1. See [LICENSE](LICENSE) for the terms on main. The tagged binaries have a separate review.

## Published builds

- [x] [Lunar](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/releases/tag/v2026.12.29) has the installer and SHA256SUMS. Its release notes link to both Synapse downloads.
- [x] [Synapse RC1](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/releases/tag/synapse-v1.0-rc1) has the APK, desktop installer, instructions and SHA256SUMS. The maintainer verified the local checksums before upload.
- [x] Lunar installer and checksum file match the GitHub release digests. On the matching source snapshot, `sha256sum -c SHA256SUMS` and `/usr/bin/python3 tools/check.py` passed for 61 payload files and 11 extensions.
- [ ] Download both releases into separate empty folders and verify the assets again. Both ship a file called SHA256SUMS. For Lunar also supply optional/hexane-sentinel-2.py from the tag or check just the installer. Consider separate installer-only checksums in future releases.
- [ ] Test install, sign-in and rollback on a fresh Zorin 18 account. Confirm Lunar works without the phone companion and that the paired tile works after installing it.
- [ ] Test the signed APK on a separate Android 12+ device. Reject a wrong pairing, pair correctly, transfer a file each way, reconnect, test media and clipboard, then check Neural Control, Relay cursor, taskbar and latency. Record OS versions and results.
- [ ] Keep both builds marked as prereleases pending review.

## Scope and remaining review

| Component | Treatment | Review |
| --- | --- | --- |
| Independently authored installer, tools, settings, recovery, optional Sentinel and renderer code | [MIT](https://opensource.org/license/mit) for permissive reuse, including commercial modification and redistribution with notices | Confirm ownership and identify any borrowed code. Check linked libraries separately. |
| GNOME Shell extensions in source/ext | [GPL-2.0-or-later](https://spdx.org/licenses/GPL-2.0-or-later.html) for the combined extensions | Review [GNOME guidance](https://gjs.guide/extensions/review-guidelines/review-guidelines.html), preserve upstream credits and check compatibility file by file. Keep corresponding source available. |
| Artwork, cursors, sounds, screenshots and branding | Exclude from the proposed code grant pending review | Document origin and distribution rights, including any third-party content in screenshots. |
| Selene terrain and live data | Preserve provider-specific terms | Retain source/NOTICE. Check [CGI Moon Kit](https://svs.gsfc.nasa.gov/4720/) credits for the derived terrain. Review [Open-Meteo terms](https://open-meteo.com/en/terms) and [air quality attribution](https://open-meteo.com/en/docs/air-quality-api). Expand the UI and bundled notice to include the requested CAMS ENSEMBLE and Open-Meteo references. |
| Synapse release assets | Separate review for the Android and desktop apps | The Lunar tag does not supply the Synapse app sources. Identify the matching source revision, dependencies and rights before extending any grant to those files. |

## Licensing work before wider distribution

- [ ] Confirm the rights holder and contributor permissions. Record contributor sign-off for any external contributions.
- [ ] Prioritize the already published APK. Inspect its embedded notices, native libraries and the exact freeRDPCore-debug.aar build. Record the upstream version and modifications. Review [FreeRDP](https://github.com/FreeRDP/FreeRDP), [Apache 2.0 section 4](https://www.apache.org/licenses/LICENSE-2.0#redistribution), AndroidX and [SQLCipher edition-specific notices](https://www.zetetic.net/sqlcipher/license/). Supply missing notices promptly in the distribution and app where required.
- [ ] Compare the released desktop archive with its build inputs. Distinguish bundled files from dependencies fetched at install time. Check the Python and Qt dependency terms.
- [x] Confirm commercial reuse is intended. Prepare a [scope map](LICENSE), license texts and README update.
- [ ] Resolve any additional contributor credits, upstream notices and matching source links before the next binary release.
- [x] Add the SQLCipher Android 4.17.0 and FreeRDP license texts to the source tree. See [third-party notices](THIRD-PARTY.md).
- [x] Verify that a fresh Lunar rebuild carries the code licenses and that a second build is byte-identical.
- [ ] Include notices inside standalone packages. Rebuild and verify manifests, signatures and checksums. Publish corrected builds under new tags with clear upgrade notes. Keep signing keys, pairing data, local credentials and personal backups out of the repository.
