"""Package the preview against the stable core in this checkout."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib, runpy

root=Path(__file__).resolve().parents[1]
cli=root/'tools/light_preview.py'
names=runpy.run_path(str(cli))['FILES']
out=root/'Lunar-Light-Preview.pyz'
with ZipFile(root/'Lunar-Installer.pyz') as stable, ZipFile(out,'w') as target:
    def put(n,data):
        target.writestr(ZipInfo(n,(2026,12,30,0,0,0)),data,compress_type=ZIP_DEFLATED)
    put('__main__.py',cli.read_bytes())
    put('core.py',stable.read('__main__.py'))
    for n in names:
        put('stable/'+n,stable.read(n))
        put('preview/'+n,(root/'source'/n).read_bytes())
print(hashlib.sha256(out.read_bytes()).hexdigest(),out.name)
