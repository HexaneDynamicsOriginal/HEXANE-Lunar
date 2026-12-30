"""Test managed display repair with temporary Linux paths and no desktop writes."""
import json, runpy, tempfile
from pathlib import Path
from types import SimpleNamespace

root = Path(__file__).resolve().parents[1]
mod = runpy.run_path(str(root/'source/__main__.py'))
_, files, info = mod['load'](root/'Lunar-Installer.pyz')
repair = mod['repair']
g = repair.__globals__
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    g.update(HOME=home, C=home/'config', D=home/'data', S=home/'state',
             I=home/'icons', E=home/'ext', B=home/'rollback.json', L=home/'terrain',
             Gio=SimpleNamespace(Settings=SimpleNamespace(sync=lambda:None)))
    records = {}
    for name in g['DISPLAY_DEC30'].keys() | g['DISPLAY_LIGHT'].keys():
        g['write'](g['path'](name),files[name])
        records[name] = [None,g['sha'](files[name])]
    baseline = json.dumps(dict(roots=[str(g[k]) for k in 'CDS'],version='2026.12.30.1',files=records)).encode()
    g['write'](g['B'],baseline)
    name = 'ext/lunar@hexane.local/glass.js'
    path = g['path'](name)
    g['write'](path,b'local edit')
    try:
        repair(files,info['version'])
    except ValueError as exc:
        assert 'Edited file' in str(exc)
    else:
        raise AssertionError('Unexpected overwrite')
    assert path.read_bytes()==b'local edit' and g['B'].read_bytes()==baseline
    g['write'](path,files[name])
    repair(files,info['version'])
    assert json.loads(g['B'].read_bytes())['version']==info['version']
    repair(files,info['version'])
