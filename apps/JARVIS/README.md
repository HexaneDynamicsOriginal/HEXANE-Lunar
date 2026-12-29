# JARVIS for Zorin

Close HEXANE Settings and JARVIS. Run from this directory as your desktop user on Zorin 18 with Python 3, GTK 3 and PyGObject.

```bash
/usr/bin/python3 -I jarvis-gemini-api.py --check &&
/usr/bin/python3 -I jarvis-gemini-api.py --install
```

Launch HEXANE JARVIS from Applications. A free Super+J shortcut is registered when possible. Local tools work separately from cloud chat. Gemini chat sends prompts and recent conversation history to Google using your own key. Enter it only in the app. The key stays in memory for the session. Your provider's limits apply.

Optional voice support downloads speech models and Python dependencies. Install python3-venv and pulseaudio-utils first. Close JARVIS and run:

```bash
/usr/bin/python3 -I jarvis-voice.py --check &&
/usr/bin/python3 -I jarvis-voice.py
```

To roll back, run the voice script with `--undo` if installed, then the API script with `--undo`. Do this before undoing Lunar, as JARVIS adds controls to compatible Orbit builds. Local notes are retained.
