import sys,os,subprocess,zipfile,shutil,json,hashlib
from pathlib import Path
H=Path.home()
D=H/'Documents/Synapse/Project/Desktop'
unit=H/'.config/systemd/user/synapse.service'
launcher=H/'.local/share/applications/com.hexane.synapse.desktop'
def cmd(*a):subprocess.run(a,check=True)
def system(*args):cmd('/usr/bin/systemctl','--user',*args)
def install():
    with zipfile.ZipFile(sys.argv[0]) as z:
        files={k:z.read(k) for k in z.namelist() if k!='__main__.py'}
    for name,data in files.items():
        if name not in {'main.py','engine.py','media_link.py','media_probe.py','synapse_relay.py','interlock.svg','launch.py','bridge.py','model.py','requirements.txt'}:sys.exit('Unexpected file')
        if name.endswith('.py'):compile(data,name,'exec')
    if sys.argv[1:]==['--check']:print('Verified desktop payload.');return
    if sys.argv[1:]:sys.exit('Expected --check or no argument')
    if not os.getuid():sys.exit('Run without sudo.')
    if any(p.exists() or p.is_symlink() for p in (D,unit,launcher,unit.with_name('synapse.service.d'))):
        sys.exit('Existing Synapse installation preserved. Use a fresh account.')
    if subprocess.run(['/usr/bin/systemctl','--user','cat','synapse.service'],capture_output=True).returncode==0:sys.exit('Existing Synapse service preserved.')
    if any(c in str(H) for c in '%"\\$\n\r'):sys.exit('Unsupported home path')
    created=[]
    D.mkdir(parents=True,exist_ok=False)
    try:
        for k,b in files.items():(D/k).write_bytes(b)
        cmd('/usr/bin/python3','-I','-m','venv',str(D/'.venv'))
        py=str(D/'.venv/bin/python')
        cmd(py,'-I','-m','pip','--isolated','install','-r',str(D/'requirements.txt'))
        cmd(py,'-B',str(D/'launch.py'),'--probe')
        for p,txt in [(unit,'[Unit]\nDescription=Synapse desktop bridge\nPartOf=graphical-session.target\nAfter=graphical-session-pre.target\n[Service]\nWorkingDirectory=%h/Documents/Synapse/Project/Desktop\nExecStart="%h/Documents/Synapse/Project/Desktop/.venv/bin/python" -B "%h/Documents/Synapse/Project/Desktop/launch.py" --background\nRestart=on-failure\nRestartSec=5\n[Install]\nWantedBy=graphical-session.target\n'),(launcher,f'[Desktop Entry]\nName=Synapse\nType=Application\nIcon={D}/interlock.svg\nExec="{py}" -B "{D}/launch.py"\nTerminal=false\nCategories=Utility;\n')]:
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('x') as out:created.append(p);out.write(txt)
        system('daemon-reload');system('enable','--now',unit.name)
    except BaseException:
        if unit in created:subprocess.run(['systemctl','--user','disable','--now',unit.name])
        for p in created:p.unlink(missing_ok=True)
        shutil.rmtree(D)
        subprocess.run(['systemctl','--user','daemon-reload'])
        raise
    print('Open Synapse to pair your phone. Use Lunar for Quick Settings.')
if __name__=='__main__':install()
