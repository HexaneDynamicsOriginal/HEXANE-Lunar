# Synapse RC1 source snapshot

[Install the signed Android APK and Linux companion from the RC1 release](https://github.com/HexaneDynamicsOriginal/HEXANE-Lunar/releases/tag/synapse-v1.0-rc1). Verify its SHA256SUMS. Use a trusted network and keep pairing information private. Neural Control and Relay are optional.

This is a reconstruction from the saved project and RC1 patches. It has not been matched byte-for-byte to the released binaries. The Android project needs SDK 37, a compatible Android Gradle plugin and the matching external FreeRDP Android library in `Android/app/libs/freeRDPCore-debug.aar`. That AAR and signing keys are excluded. See the repository's third-party notices. No independent Android rebuild has been verified.

Rebuild the desktop archive from a clean checkout:

```bash
python3 -m zipapp Desktop -c -o Synapse-Desktop.pyz
/usr/bin/python3 -I Synapse-Desktop.pyz --check
```

The check validates the archive without starting services. Running without arguments installs the per-user service. Requires a fresh account, python3-venv, PyGObject and internet access.
