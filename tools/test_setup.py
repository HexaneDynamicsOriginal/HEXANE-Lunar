"""Suite tests with no privileged operations or systemd calls."""
import os,sys,runpy,tempfile,subprocess
from pathlib import Path
from unittest.mock import patch

kit=Path(__file__).resolve().parents[1]/'Lunar-Setup.pyz'
subprocess.run([sys.executable,'-I',kit,'--check'],check=True)
with tempfile.TemporaryDirectory() as tmp:
    home=Path(tmp)
    os.environ.update(HOME=tmp,XDG_DATA_HOME=tmp+'/data',XDG_CONFIG_HOME=tmp+'/config',XDG_STATE_HOME=tmp+'/state',GSETTINGS_BACKEND='memory')
    os.environ.pop('DBUS_SESSION_BUS_ADDRESS',None)
    ns=runpy.run_path(str(kit))
    apply=ns['apply']
    g=apply.__globals__
    assert g['BUNDLE']==kit
    paths=g['PATHS']
    g['DATA'].mkdir()
    events=[]
    progress=lambda v,s:events.append((v,s))
    def forbidden(*a):raise AssertionError('Unexpected admin operation')
    with patch.dict(g,dependencies=lambda keys:None,admin=forbidden):
        marker=paths['pulse'][0]
        marker.mkdir(parents=True)
        (marker/'existing').write_text('Keep')
        apply(['pulse','focus'],False,progress)
        assert list(g['history']()[-1]['items'])==['focus']
        assert (paths['focus'][0]/'manifest.json').exists()
        apply([],True,progress)
        assert not paths['focus'][0].exists() and (marker/'existing').read_text()=='Keep'
        assert not g['history']()
        def fault(k,r):
            if k=='study':raise RuntimeError('Test cancellation')
            return ns['install'](k,r)
        with patch.dict(g,install=fault):
            try:apply(['focus','study'],False,progress)
            except RuntimeError as e:assert 'Test cancellation' in str(e)
            else:raise AssertionError('expected cancellation')
        assert list(g['history']()[-1]['items'])==['focus']
        apply([],True,progress)
        if '--gtk' in sys.argv:
            apply(['jarvis','sentinel'],False,progress)
            assert all(paths[k][0].exists() for k in ['jarvis','sentinel'])
            apply([],True,progress)
            assert not any(paths[k][0].exists() for k in ['jarvis','sentinel'])
        assert not g['history']()
print('Setup selection, cancellation and rollback passed')
