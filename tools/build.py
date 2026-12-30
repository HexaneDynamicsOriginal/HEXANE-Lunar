"""Deterministic zipapp build from the manifest's explicit file allowlist."""
import hashlib, json, zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root/'source'
spec=src/'manifest.json'
manifest=json.loads(spec.read_bytes())
# Preserve the original data credits and replace only the generated appendix.
marker = b'\n--- Lunar distribution terms ---\n'
notice = src / 'NOTICE'
credits = notice.read_bytes().split(marker, 1)[0].rstrip() + b'\n'
terms = ['LICENSE', 'LICENSES/MIT.txt', 'LICENSES/GPL-2.0-or-later.txt']
appendix = b'\n'.join(name.encode() + b'\n' + (root/name).read_bytes() for name in terms)
notice.write_bytes(credits + marker + b'Weather and air quality: https://open-meteo.com/en/docs/air-quality-api\nCAMS ENSEMBLE and Open-Meteo. https://svs.gsfc.nasa.gov/4720/ (terrain)\n' + appendix)
files={n:(src/n).read_bytes() for n in ['__main__.py',*sorted(manifest['files'])]}
sha=lambda v:hashlib.sha256(v).hexdigest()
manifest.update(version='2026.12.30.4',program=sha(files['__main__.py']),files={n:sha(v) for n,v in files.items() if n!='__main__.py'})
files['manifest.json']=(json.dumps(manifest,indent=2)+'\n').encode()
spec.write_bytes(files['manifest.json'])
with zipfile.ZipFile(root/'Lunar-Installer.pyz','w') as z:
    for name,data in files.items():
        i=zipfile.ZipInfo(name,(2026,12,29,0,0,0))
        i.create_system=3
        i.external_attr=(0o100755 if name=='selene/render' else 0o100644)<<16
        z.writestr(i,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
print(sha((root/'Lunar-Installer.pyz').read_bytes()))
outputs = ['Lunar-Installer.pyz', 'optional/hexane-sentinel-2.py']
(root/'SHA256SUMS').write_text(''.join(sha((root/n).read_bytes()) + '  ' + n + '\n' for n in outputs))
