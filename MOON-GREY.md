# Moon Grey R2 · Fresh-install preview

This is the full desktop and app installer with revised window controls, selected sidebar colours and more compact Quick Access spacing. The stable installer is unchanged. Synapse keeps its existing design.

Use a clean Zorin OS 18 x86-64 VM snapshot with GNOME Shell 46. Follow the [recommended Zorin layout](README.md#1-choose-the-recommended-layout) first. Setup skips components with existing files, so it will not upgrade a previous preview. Keep your original installer for rollback.

Download [Lunar-Moon-Grey-R2.pyz](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/raw/refs/heads/main/Lunar-Moon-Grey-R2.pyz) and [Lunar-Moon-Grey-R2.sha256](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/raw/refs/heads/main/Lunar-Moon-Grey-R2.sha256) to Downloads. Run as your desktop user.

```bash
cd ~/Downloads &&
sha256sum -c Lunar-Moon-Grey-R2.sha256 &&
/usr/bin/python3 -I Lunar-Moon-Grey-R2.pyz --check &&
/usr/bin/python3 -I Lunar-Moon-Grey-R2.pyz
```

Select your apps and install. **Sign out and back in once.** Test PULSE window dragging, resizing, maximise/restore, minimise and close-to-tray. Check the Sentinel title, sidebar highlights and Quick Access at your usual display scale. Please redact any pairing keys, QR codes and network identifiers before sharing screenshots.

## Build from source

From the repository root on Zorin with GTK 3, Python GI and GLib schema tools installed, run `/usr/bin/python3 -I tools/build_moon.py`. This builds in a temporary copy, embeds the PULSE frame from `tools/moon_frame.py`, checks the core and companion packages and writes the R2 installer and checksum to the repository root. The stable build inputs remain unchanged.
