# PULSE Apex RC3

For an existing Lunar desktop use `/usr/bin/python3 -I Lunar-Installer.pyz --install-pulse` from the repository root. The same app is available separately via `/usr/bin/python3 -I source/Hexane-Pulse-Apex.pyz`. Install python3-venv and libxcb-cursor0 first. Requires internet for PySide6 Essentials and psutil.

The app lives in ~/Documents/Pulse/Project with its own environment. Unavailable sensors, including temperature on many guests, have no reported value. No privileged GPU collector is included. Lunar rollback leaves PULSE installed.

To rebuild from this directory run `python3 -m zipapp . -c -o ../../source/Hexane-Pulse-Apex.pyz` on a clean checkout. Run tools/build.py from the repository root afterwards.
