# Study Shield for Zorin

Opt-in, experimental system service for a dedicated single-user laptop. Keep separate from the Lunar desktop install. Pair a time-based authenticator before activating. Save your work first. Activation can immediately terminate other GUI apps without saving and applies a machine-wide Brave policy. The service remembers activation across reboots. Three fresh codes are needed to turn it off. Keep access to your authenticator and an administrator account. Avoid shared or managed computers.

Run from this folder on a fresh test machine after reviewing the service and scripts.

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 python3-pyotp python3-qrcode
sudo bash install.sh
```

Open Study Shield from Applications. Pairing and activation are separate steps. The system service runs as root. Its local socket and application enforcement are scoped to the installing user. A local app running as that user can access the socket. Never share the QR code, setup key or state directory.

To retire the service, turn off the shield first, then run `sudo systemctl disable --now study-shieldd.service`. This preserves pairing and installed files. Validate in a disposable VM before relying on it. Live enforcement was not tested in this build.
