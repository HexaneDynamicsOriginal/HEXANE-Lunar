"""Reproducible suite archive. No working directories or machine state included."""
from pathlib import Path
import io, hashlib, json, zipfile
root=Path(__file__).resolve().parents[1]
apps=root/'apps'

def archive(files):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for name,data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name,(2026,12,30,0,0,0)),data)
    return buf.getvalue()

def collect(folder,names):
    return {n:(apps/folder/n).read_bytes() for n in names.split()}

payload={'app_glass.py':(root/'tools/app_glass.py').read_bytes(),
         'core.pyz':(root/'Lunar-Installer.pyz').read_bytes(),
         'pulse.pyz':(root/'source/Hexane-Pulse-Apex.pyz').read_bytes(),
         'sentinel.py':(root/'optional/hexane-sentinel-2.py').read_bytes(),
         'synapse.pyz':archive(collect('Synapse/Desktop','__main__.py bridge.py engine.py interlock.svg launch.py main.py media_link.py media_probe.py model.py requirements.txt synapse_relay.py')),
         **collect('JARVIS','jarvis-gemini-api.py jarvis-voice.py')}
for name,folder,names in [
    ('study','Study-Shield','install.sh study-shield.png study-shield.desktop study-shieldd.service study_shield_qr.py study_shield_totp.py study_shield_ui.py study_shieldd.py'),
    ('focus','Focus-YouTube','common.js content.js manifest.json popup.css popup.html popup.js')]:
    payload.update({name+'/'+n:b for n,b in collect(folder,names).items()})
digest=lambda b:hashlib.sha256(b).hexdigest()
main=(root/'setup/main.py').read_bytes()
compile(main,'main.py','exec')
data=archive({**payload,'__main__.py':main,'checks.json':json.dumps({n:digest(b) for n,b in payload.items()},sort_keys=True).encode()})
(root/'Lunar-Setup.pyz').write_bytes(data)
print(digest(data),' Lunar-Setup.pyz')
