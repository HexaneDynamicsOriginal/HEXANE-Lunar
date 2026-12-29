# HEXANE Lunar

**2026.12.29.1** • Zorin OS 18 on x86-64 • GNOME Shell 46

Lunar adds a moon-phase wallpaper, floating taskbar, desktop clock and media controls, Moon Grey styling, Orbit 4 notifications, animation controls and configurable Quick Settings. HEXANE Settings 3 includes PULSE Pro and Stats for Nerds. HEXANE Recovery is bundled.

## Inspect the installer

Run `python3 -I Lunar-Installer.pyz --help` for options or `python3 -I Lunar-Installer.pyz --list` to verify the archive and list its contents. Both work without PyGObject. Use `--check` on the target desktop to check GNOME and its dependencies. A missing prerequisite returns an error and leaves the desktop untouched.

## Already running Lunar?

Keep this release as a restore kit. It contains the project defaults, not a snapshot of your own laptop. To export your current supported Lunar profiles, files and settings, run the following from this folder.

```bash
/usr/bin/python3 -I Lunar-Installer.pyz --pack
```

Keep the result in ~/Lunar-Backups private. It can contain your preferences and local changes. Back up personal documents and companion apps separately.

## Install on a fresh desktop account

Choose a layout with Zorin Taskbar enabled. Run as your desktop user in the extracted folder. You need the Zorin GNOME session, Python 3, PyGObject, GTK 3, Pycairo, GdkPixbuf and glib-compile-schemas.

```bash
/usr/bin/python3 -I Lunar-Installer.pyz --check && /usr/bin/python3 -I Lunar-Installer.pyz --install
```

Sign out and back in once. Open HEXANE Settings from Applications. The installer preserves existing Lunar installations and refuses conflicting files. The environment check alone does not guarantee a conflict-free install.

## Remove

If you enabled PULSE tracking, stop tracking in PULSE → Stats for Nerds first. Close Settings and run the following on the account set up with this kit.

```bash
/usr/bin/python3 -I Lunar-Installer.pyz --undo
```

Sign out and back in once. Modified files can block removal to prevent data loss. Profiles, caches and generated wallpaper can remain.

## Scope and privacy

- The installer contains 11 Shell extensions, GTK styling, cursors, Orbit sounds, the Selene renderer and terrain, Settings and Recovery. It does not modify boot, firmware, login or firewall configuration.
- Synapse and Study Shield menu entries are included. Their separate services and apps, Relay, JARVIS and phone credentials are outside this desktop kit. Some controls require those services.
- Weather and air quality use the Gurugram city preset via Open-Meteo. See source/NOTICE for data attribution. Local PULSE history is opt-in. Historic temperatures cannot be reconstructed.
- Sentinel 2 is a separate optional utility in optional/. Inspect it first. Run it with --check for prerequisites, without arguments to install or with --undo to restore its previous version. It can change network policies on request.

## Licensing

See [LICENSE](LICENSE) for the scope and when the terms take effect. The listed standalone tools use MIT and the GNOME Shell extensions use GPL-2.0-or-later. Both allow commercial use. See [third-party notices](THIRD-PARTY.md) and the [release checklist](RELEASE-CHECKLIST.md) for outstanding reviews of Synapse, artwork and third-party materials.

## Source and checks

The source/ folder is the unpacked installer. The files named settings and recovery are Python. The source manifest lists the payload. Use the following to check the original download, rebuild and validate. A rebuild overwrites the archive and regenerates its embedded hashes, source/NOTICE and SHA256SUMS. Run builds in a clean working copy. Read the packaged terms with `unzip -p Lunar-Installer.pyz NOTICE` after rebuilding. The offline verifier needs glib-compile-schemas. Node, when installed, also checks JavaScript syntax. Live GSettings checks run on the target desktop with `--check`.

```bash
sha256sum -c SHA256SUMS
/usr/bin/python3 tools/build.py
/usr/bin/python3 tools/check.py
/usr/bin/python3 tools/test_cli.py
```

The prebuilt Linux renderer is included. To rebuild it on Zorin with GCC and GdkPixbuf development files, run `gcc -O3 source/selene/moon.c -o source/selene/render -lm $(pkg-config --libs gdk-pixbuf-2.0)` before rebuilding the archive. The relief data is supplied separately from the executable inside source/selene.

The release was tested against an isolated home and in-memory GNOME settings with a Zorin Taskbar schema. Live rendering and Shell behavior still require a Zorin session.
## Desktop showcase

![Lunar desktop](screenshots/desktop.webp)

### Before Lunar
![Original desktop](screenshots/before.webp)

### Customisation
![HEXANE Settings](screenshots/settings.webp)
![Orbit settings](screenshots/orbit-settings.webp)
![Recovery](screenshots/recovery.webp)

### Companion projects
![JARVIS](screenshots/jarvis.webp)
![PULSE](screenshots/pulse.webp)
