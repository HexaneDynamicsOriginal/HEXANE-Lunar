"""Deterministic zipapp build from the manifest's explicit file allowlist."""
import hashlib, json, zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root/'source'
spec=src/'manifest.json'
manifest=json.loads(spec.read_bytes())
files={n:(src/n).read_bytes() for n in ['__main__.py',*sorted(manifest['files'])]}
sha=lambda v:hashlib.sha256(v).hexdigest()
manifest.update(version='2026.12.29',program=sha(files['__main__.py']),files={n:sha(v) for n,v in files.items() if n!='__main__.py'})
files['manifest.json']=(json.dumps(manifest,indent=2)+'\n').encode()
spec.write_bytes(files['manifest.json'])
with zipfile.ZipFile(root/'Lunar-Installer.pyz','w') as z:
    for name,data in files.items():
        i=zipfile.ZipInfo(name,(2026,12,29,0,0,0))
        i.create_system=3
        i.external_attr=(0o100755 if name=='selene/render' else 0o100644)<<16
        z.writestr(i,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
print(sha((root/'Lunar-Installer.pyz').read_bytes()))
