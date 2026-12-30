# Moon Grey R2

Moon Grey R2 ships as the default [Lunar Setup](README.md) in v2026.12.31.1. The installer keeps the internal 2026.12.30.4 Moon Grey R2 label. Synapse retains its own styling.

The R2 preview and the v2026.12.31.1 release installer are byte-for-byte identical. The main branch installer now includes the new Study Shield icon for fresh installs. If you tested R2, keep your installer for rollback and skip reinstalling. Setup skips existing apps. Display repair does not upgrade them.

## Rebuild from source

```sh
python3 tools/build.py
python3 tools/build_setup.py
sha256sum -c Lunar-Setup.sha256
```
