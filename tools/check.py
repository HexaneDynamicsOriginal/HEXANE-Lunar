"""Read-only archive, schema and source consistency checks."""
from pathlib import Path
import runpy,subprocess,shutil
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
module['compile_schemas'](files.copy())
print('Passed',info['version'],len(files),'payload files,',len(module['ids'](files)),'extensions')
