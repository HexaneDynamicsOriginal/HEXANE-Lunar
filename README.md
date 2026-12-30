# HEXANE Lunar

**2026.12.31.1 + Study Shield icon (main)** • Zorin OS 18 on x86-64 • GNOME Shell 46

Lunar adds a moon-phase wallpaper, floating taskbar, desktop clock and media controls, Moon Grey styling, Orbit 4 notifications, animation controls and configurable Quick Settings. HEXANE Settings 3 includes PULSE Pro and Stats for Nerds. HEXANE Recovery is bundled.

[Moon Grey R2](MOON-GREY.md) · [Installation guide](#1-choose-the-recommended-layout) · [Before and after](#desktop-showcase) · [Press kit](LUNAR-PRESS.md) · [Report a bug](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/issues)

![HEXANE Lunar on Zorin OS with a moon-phase wallpaper and three floating taskbar sections](screenshots/desktop.webp)

## 1. Choose the recommended layout

For best results, open **Zorin Appearance → Layout** before installing Lunar. Choose the **middle preview in the screenshot**. Look for four rows of six app icons and a bottom taskbar with five centered icons. Scroll until you see that pattern. Leave Zorin Taskbar enabled.

<img src="screenshots/recommended-layout.webp" width="560" alt="Zorin Appearance showing the recommended app grid and centered bottom taskbar in the middle preview">

Choose **Light** or **Dark** in Zorin Appearance. Lunar follows the system style for the taskbar, Quick Settings, calendar and desktop weather. Custom Quick Settings palettes are preserved. Some surfaces, including Orbit and HEXANE Settings, retain dark styling. Maximise a window to merge the three islands and restore it to split them again.

## 2. Download, verify and launch Lunar Setup

[Download Lunar-Setup.pyz](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/raw/refs/heads/main/Lunar-Setup.pyz) · [SHA256SUMS](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/raw/refs/heads/main/Lunar-Setup.sha256)

Open Terminal with **Ctrl + Alt + T**. Paste this whole block for the main branch build with the new [Study Shield icon](apps/Study-Shield/study-shield.png). It installs curl if needed, downloads the installer to a versioned folder, checks its SHA-256 and opens Setup only if both checks pass. Run Setup as your normal desktop user.

```bash
(
  set -e
  if ! command -v curl >/dev/null; then
    sudo apt update
    sudo apt install -y curl
  fi
  mkdir -p "$HOME/Downloads/HEXANE-2026.12.31.1-icon"
  cd "$HOME/Downloads/HEXANE-2026.12.31.1-icon"
  curl -fL --retry 3 -o Lunar-Setup.pyz https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/raw/refs/heads/main/Lunar-Setup.pyz
  echo '04527bb9123b183388e72ec34b4a57ca6c26220fca61d19119d1e1bf0c60cd8a  Lunar-Setup.pyz' | sha256sum -c -
  /usr/bin/python3 -I Lunar-Setup.pyz --check
  /usr/bin/python3 -I Lunar-Setup.pyz
)
```

**Already on Moon Grey R2?** No reinstall is needed. Keep the original installer for rollback. Setup preserves existing apps. The repair command below only covers managed display files.

**Already have Lunar?** Close the installer window and run the command below from your normal account. It updates managed display files and preserves local edits. Keep the Setup file that originally installed your apps for batch rollback. Sign out once if prompted.

```bash
/usr/bin/python3 -I "$HOME/Downloads/HEXANE-2026.12.31.1-icon/Lunar-Setup.pyz" --repair
```

If you used a Light preview, run the same repair command. Preview 4 is built in. Retire the old preview updater after upgrading.

### Optional GNOME Terminal transparency

On compatible builds, use the commands below from the download directory to inspect the default profile and apply 15% background transparency. Open a fresh Terminal window afterward. This is separate from desktop setup and does not change other applications.

```bash
cd "$HOME/Downloads/HEXANE-2026.12.31.1-icon"
/usr/bin/python3 -I Lunar-Setup.pyz --terminal --check
/usr/bin/python3 -I Lunar-Setup.pyz --terminal --apply
```

To restore the prior profile values, use `/usr/bin/python3 -I Lunar-Setup.pyz --terminal --undo` in the same directory.

## 3. Select your apps

![Lunar Setup component picker](setup/preview.png)

Back up your work and close companion apps. Existing files are preserved and the corresponding options are disabled. Review the selection and package list before clicking Install. System package installation may ask for administrator authentication. An internet connection is required for missing packages, Python environments and voice models. Sign out and back in once when prompted.

- Preselected on a fresh desktop: Lunar, PULSE Apex, Synapse Desktop, Sentinel and JARVIS. Synapse starts a per-user service. Gemini chat needs your own key. [Set up Synapse on Android](#synapse-on-android).
- Optional: JARVIS voice, Study Shield and Focus YouTube. [Study Shield](apps/Study-Shield/) installs a privileged service. Enforcement starts off. Activating it can terminate apps with unsaved work and impose a system-wide Brave policy.
- Focus YouTube extracts to ~/.local/share/hexane-focus-youtube by default. Choose Load unpacked in your browser. Android apps and browser permissions are handled on their respective platforms.

### Synapse on Android

> **RC1 installation notice** — Google Play Protect has blocked installation on some phones. An appeal has been submitted. If you see a block, leave Play Protect enabled and skip the phone app. Lunar’s desktop features work independently.

**Synapse requires a separate app on your Android phone.** Lunar Setup installs only the desktop side. iPhones are unsupported. You can skip this step if you don't use Synapse.

1. Open [Download Synapse for Android (APK, RC1)](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/releases/download/synapse-v1.0-rc1/Synapse-Android.apk) on your phone.
2. Open the downloaded `Synapse-Android.apk` and tap **Install**.
3. Open Synapse Desktop on your computer and Synapse on your phone. Use the phone app to scan the pairing QR code shown on the desktop.

[Release notes and checksums](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/releases/tag/synapse-v1.0-rc1)

## 4. Verify after signing back in

If you selected Lunar desktop, run the following in Terminal. Expect 11 active HEXANE extensions on a fresh account.

```bash
gnome-extensions list --active | grep -F '@hexane.local'
```

## Troubleshooting: taskbar display issues

If the taskbar looks incorrect (overlapping islands, duplicated clock or a visible background strip), open **HEXANE Settings → Taskbar** and note the current **Island height**.

1. Change Island height to a different value and click **Apply** if prompted.
2. Change it back to your preferred height and click **Apply** again if prompted.

This one-time adjustment refreshes the taskbar layout. The fix persists across restarts; no reinstall is needed.

## Reopen Setup or undo changes

If you used the download commands above, reopen the same installer with this command.

```bash
/usr/bin/python3 -I "$HOME/Downloads/HEXANE-2026.12.31.1-icon/Lunar-Setup.pyz"
```

**Undo last install** reverses the most recent batch from this exact setup file. Keep it. Turn off Study Shield, restore any Sentinel policies, stop PULSE tracking, close apps and remove manually loaded browser extensions first. Undo retains system packages, downloads, user data and hidden .hexane-rollback- archives alongside retired paths. If installation stops, completed steps stay installed. Reopen the same file to retry missing components or undo. If you installed other components later, undo those first.

Use `python3 -I Lunar-Setup.pyz --check` to verify offline. Rebuild with `python3 tools/build_setup.py` after building the core, then run `python3 tools/test_setup.py`. The suite wraps the 2026.12.30.4 core with Moon Grey R2 styling. The remaining instructions apply to the standalone core installer.

## Standalone desktop installer

[Download Lunar-Installer.pyz](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/raw/refs/heads/main/Lunar-Installer.pyz) · [Checksums](SHA256SUMS) · [Companion apps and source](apps/) · [Synapse Android and Linux downloads](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/releases/tag/synapse-v1.0-rc1)

Use this build for a new install. The initial December 29 release predates the PyGObject startup fix, six GNOME metadata corrections, wallpaper and panel fixes, and optional PULSE Apex. Work in the download directory. Verify the installer hash against the first line of SHA256SUMS with `sha256sum Lunar-Installer.pyz`.

If the GTK bindings or schema tools are missing, install the Zorin dependencies before continuing. Only package installation needs sudo.

```bash
sudo apt update
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 libglib2.0-bin libglib2.0-dev-bin python3-venv libxcb-cursor0
```

## Inspect the installer

Run `python3 -I Lunar-Installer.pyz --help` for options or `python3 -I Lunar-Installer.pyz --list` to verify the archive and list its contents. Both work without PyGObject. Use `--check` on the target desktop to check GNOME and its dependencies. A missing prerequisite returns an error and leaves the desktop untouched.

## Already running Lunar?

For installer-managed builds 2026.12.29.1, 2026.12.29.2, 2026.12.30.1 and 2026.12.30.3, run `/usr/bin/python3 -I Lunar-Installer.pyz --repair` to apply display fixes. Modified files are protected. Follow the sign-out prompt if changes were made. Earlier builds need a separate review before migration.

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

For Lunar plus the separate [PULSE Apex](apps/PULSE/) dashboard, substitute `--install-with-pulse` for `--install` above. This downloads dependencies. If Lunar is already installed or only PULSE failed, run `/usr/bin/python3 -I Lunar-Installer.pyz --install-pulse`. Temperature may be unavailable in VMs.

Sign out and back in once. Open HEXANE Settings from Applications. The installer preserves existing Lunar installations and refuses conflicting files. The environment check alone does not guarantee a conflict-free install.

## Remove

Undo any optional JARVIS voice and app changes first. Standalone PULSE is maintained separately. If you enabled PULSE tracking, stop tracking in PULSE → Stats for Nerds first. Close Settings and run the following on the account set up with this kit.

```bash
/usr/bin/python3 -I Lunar-Installer.pyz --undo
```

Sign out and back in once. Modified files can block removal to prevent data loss. Profiles, caches and generated wallpaper can remain.

## Scope and privacy

To report a suspected vulnerability, follow the [security policy](SECURITY.md).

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
/usr/bin/python3 tools/test_apps.py
```

The prebuilt Linux renderer is included. To rebuild it on Zorin with GCC and GdkPixbuf development files, run `gcc -O3 source/selene/moon.c -o source/selene/render -lm $(pkg-config --libs gdk-pixbuf-2.0)` before rebuilding the archive. The relief data is supplied separately from the executable inside source/selene.

The release was tested against an isolated home and in-memory GNOME settings with a Zorin Taskbar schema. Live rendering and Shell behavior still require a Zorin session.
## Lunar Fastfetch (optional)

The [Moon Grey preset](optional/Lunar-Fastfetch.jsonc) draws the HEXANE logo in cyan and white and shows a compact system summary. It works best in a dark terminal at least 80 columns wide. Lunar Setup leaves your Fastfetch settings alone.

With [Fastfetch](https://github.com/fastfetch-cli/fastfetch#installation) installed, preview the preset without changing your default configuration.

```bash
curl -fL https://raw.githubusercontent.com/HexaneDynamicsOriginal/HEXANE-Lunar/main/optional/Lunar-Fastfetch.jsonc -o "$HOME/Downloads/Lunar-Fastfetch.jsonc" &&
fastfetch -c "$HOME/Downloads/Lunar-Fastfetch.jsonc"
```

To make it the default, run this after previewing. An existing config gets a numbered backup in the same folder.

```bash
dir="${XDG_CONFIG_HOME:-$HOME/.config}/fastfetch"
mkdir -p "$dir" &&
cp --backup=numbered "$HOME/Downloads/Lunar-Fastfetch.jsonc" "$dir/config.jsonc" &&
fastfetch
```

The preset omits your username and hostname. Check the shell prompt and window title before sharing screenshots.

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
