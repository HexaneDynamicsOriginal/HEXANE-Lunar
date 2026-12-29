"""Offline packaging regressions. Never start a desktop, VPN or privileged service."""
from pathlib import Path
import hashlib, json, re, shutil, subprocess, sys, tempfile, zipapp, zipfile
from xml.etree import ElementTree as ET

root=Path(__file__).resolve().parents[1]
apps=root/'apps'
for path in apps.rglob('*'):
    if not path.is_file():
        continue
    if path.suffix=='.py':
        compile(path.read_bytes(),str(path),'exec')
    elif path.suffix=='.js' and shutil.which('node'):
        subprocess.run(['node','--check',path],check=True)
    elif path.suffix=='.sh':
        subprocess.run(['bash','-n',path],check=True)
    elif path.suffix in ('.xml','.svg'):
        ET.parse(path)
focus=apps/'Focus-YouTube'
manifest=json.loads((focus/'manifest.json').read_bytes())
for name in [manifest['action']['default_popup'], *manifest['content_scripts'][0]['js']]:
    assert (focus/name).is_file()
with zipfile.ZipFile(root/'source/Hexane-Pulse-Apex.pyz') as z:
    assert set(z.namelist())=={'__main__.py','pulse.py','pulse.svg'}
    for n in z.namelist():
        assert z.read(n)==(apps/'PULSE'/n).read_bytes()
voice=(apps/'JARVIS/jarvis-voice.py').read_text()
assert hashlib.sha256((apps/'JARVIS/jarvis-gemini-api.py').read_bytes()).hexdigest()==re.search("OLD='([0-9a-f]+)'",voice)[1]
with tempfile.TemporaryDirectory() as d:
    kit=Path(d)/'synapse.pyz'
    zipapp.create_archive(apps/'Synapse/Desktop',kit,filter=lambda p:'__pycache__' not in p.parts)
    subprocess.run([sys.executable,'-I',kit,'--check'],check=True)
print('Companion packaging checks passed')
