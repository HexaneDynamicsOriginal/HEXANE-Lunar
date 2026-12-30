"""Use disposable paths to exercise the actual preview zipapp."""
import json,hashlib,os,subprocess,sys,tempfile,zipfile,runpy
from pathlib import Path

root=Path(__file__).resolve().parents[1]
kit=root/'Lunar-Light-Preview.pyz'
names=runpy.run_path(str(root/'tools/light_preview.py'))['FILES']
with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(kit) as z:
    home=Path(d)
    paths=[home/key for key in ('config','data','state')]
    cfg,data,state=paths
    env=dict(os.environ,HOME=d,XDG_CONFIG_HOME=str(cfg),XDG_DATA_HOME=str(data),
             XDG_STATE_HOME=str(state),GSETTINGS_BACKEND='memory')
    record=state/'hexane-lunar-installer/rollback.json'
    record.parent.mkdir(parents=True)
    files={}
    def path(n):
        return data/'gnome-shell/extensions'/n[4:]
    def run(mode,ok=True):
        r=subprocess.run([sys.executable,'-I',kit,mode],env=env,capture_output=True,text=True)
        assert (r.returncode==0)==ok,r.stderr
    for n in names:
        path(n).parent.mkdir(parents=True,exist_ok=True)
        b=z.read('stable/'+n)
        path(n).write_bytes(b)
        files[n]=[None,hashlib.sha256(b).hexdigest()]
    for v in ('2026.12.30.1','2026.12.30.3'):
        payload=dict(version=v,roots=list(map(str,paths)),files=files)
        record.write_text(json.dumps(payload))
        run('--check')
        run('--apply')
        run('--apply')
        for n in names:assert path(n).read_bytes()==z.read('preview/'+n)
        path(names[-1]).write_bytes(b'edited')
        run('--undo',False)
        assert path(names[0]).read_bytes()==z.read('preview/'+names[0])
        path(names[-1]).write_bytes(z.read('preview/'+names[-1]))
        run('--undo')
        for n in names:assert path(n).read_bytes()==z.read('stable/'+n)
        assert json.loads(record.read_bytes())==payload
        print('Preview apply, repeat, edit protection and rollback passed',v)

# The weekday cell has a fixed width. It must never be a theme class.
desk=(root/'source/ext/lunar@hexane.local/desk.js').read_text()
theme=(root/'source/ext/moon-grey@hexane.local/extension.js').read_text()
css=(root/'source/ext/moon-grey@hexane.local/stylesheet.css').read_text()
assert "label(index===0?'Today':day,'hx-day')" in desk
for script in (desk,theme):
    assert "style_class_name('hx-day')" not in script
    assert "add_style_class_name('hx-lunar-light-scheme')" in script
    assert "remove_style_class_name('hx-lunar-light-scheme')" in script
assert '.hx-day' not in css
assert '.hx-lunar-light-scheme.hx-desk .hx-sky' in css
print('Theme/weekday class separation passed')
