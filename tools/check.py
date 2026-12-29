"""Read-only archive, schema and source consistency checks."""
from pathlib import Path
import runpy,subprocess,shutil
from xml.etree import ElementTree
root=Path(__file__).resolve().parents[1]
module=runpy.run_path(str(root/'source/__main__.py'))
main,files,info=module['load'](root/'Lunar-Installer.pyz')
assert main==(root/'source/__main__.py').read_bytes()
assert (root/'source/manifest.json').read_bytes()==__import__('zipfile').ZipFile(root/'Lunar-Installer.pyz').read('manifest.json')
for name,data in files.items():
    assert data==(root/'source'/name).read_bytes(),name
    if name.endswith('.js') and shutil.which('node'):
        subprocess.run(['node','--input-type=module','--check'],input=data,check=True)
assert b'Stats for Nerds' in files['settings']
# Confirm expected IDs even when Gio is unavailable to look them up.
for name, short in module['SC'].items():
    uuid = name + module['V']
    if uuid not in module['ids'](files):
        continue
    expected = 'org.gnome.shell.extensions.' + short
    found = {schema.get('id') for path, data in files.items()
             if path.startswith(f'ext/{uuid}/schemas/') and path.endswith('.gschema.xml')
             for schema in ElementTree.fromstring(data).findall('schema')}
    if expected not in found:
        raise SystemExit(f'Missing schema {expected}')
try:
    module['compile_schemas'](files.copy(), offline=True)
except (ValueError, subprocess.CalledProcessError) as exc:
    raise SystemExit(f'Lunar · {exc}') from exc
print('Passed',info['version'],len(files),'payload files,',len(module['ids'](files)),'extensions')
