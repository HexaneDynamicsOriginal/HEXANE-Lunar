"""HEXANE Lunar • Zorin 18 graphical suite setup."""
import fcntl, hashlib, json, os, shutil, subprocess, sys, tempfile, threading, zipfile
from pathlib import Path as P

HOME=P.home()
def xdg(key,default):
    p=P(os.environ.get('XDG_'+key+'_HOME') or HOME/default)
    return p if p.is_absolute() else HOME/default
DATA=xdg('DATA','.local/share')
STATE=xdg('STATE','.local/state')
APPS=DATA/'applications'
STORE=STATE/'hexane-suite'
HISTORY=STORE/'batches.json'
PY='/usr/bin/python3'
BUNDLE=P(sys.argv[0]).resolve()
NAMES={
 'core':('Lunar desktop','11 extensions, Settings, Recovery, Orbit and PULSE Pro'),
 'pulse':('PULSE Apex','Standalone hardware dashboard'),
 'synapse':('Synapse Desktop','Phone pairing and a background service on sign-in'),
 'sentinel':('Sentinel','Network monitor · no firewall changes during setup'),
 'jarvis':('JARVIS','Local tools and optional Gemini chat with your own key'),
 'voice':('Voice for JARVIS','Downloads speech models and audio dependencies'),
 'focus':('Focus YouTube','Extract files for manual loading in Brave or Chrome'),
 'study':('Study Shield','System service · off until activated · administrator access')}
DEFAULT={'core','pulse','synapse','sentinel','jarvis'}
PATHS={
 'core':[STATE/'hexane-lunar-installer/rollback.json',DATA/'gnome-shell/extensions/lunar@hexane.local',DATA/'hexane-settings/settings.py'],
 'pulse':[HOME/'Documents/Pulse/Project',APPS/'com.hexane.Pulse.desktop',APPS/'hexane-pulse.desktop'],
 'synapse':[HOME/'Documents/Synapse/Project/Desktop',HOME/'.local/share/applications/com.hexane.synapse.desktop',HOME/'.config/systemd/user/synapse.service'],
 'jarvis':[DATA/'hexane-jarvis/jarvis.py',APPS/'com.hexane.Jarvis.desktop',STATE/'hexane-jarvis/install.json'],
 'voice':[STATE/'hexane-jarvis/pre-voice.json'],
 'sentinel':[DATA/'hexane-sentinel/sentinel.py',APPS/'hexane-sentinel.desktop',STATE/'hexane-sentinel/previous.json'],
 'study':[P('/opt/study-shield'),P('/etc/systemd/system/study-shieldd.service'),P('/etc/study-shield')],
 'focus':[DATA/'hexane-focus-youtube']}
COMMAND={'core':['core.pyz','--install'],'pulse':['pulse.pyz','--install-only'],
         'synapse':['synapse.pyz'],'sentinel':['sentinel.py'],
         'jarvis':['jarvis-gemini-api.py','--install'],'voice':['jarvis-voice.py']}
GTK='python3-gi gir1.2-gtk-3.0'
QT='python3-venv libxcb-cursor0 libxkbcommon-x11-0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libxcb-render-util0 libegl1 libgl1'
DEPS={'core':'python3-gi-cairo python3-cairo gir1.2-gdkpixbuf-2.0 libglib2.0-bin libglib2.0-dev-bin',
      'pulse':QT,'synapse':QT+' openssl','voice':'python3-venv pulseaudio-utils',
      'study':'python3-pyotp python3-qrcode','sentinel':'iproute2'}
def exists(p):return p.exists() or p.is_symlink()
def found(k):return any(map(exists,PATHS[k]))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise RuntimeError(msg)

def unpack(root):
    with zipfile.ZipFile(BUNDLE) as z:
        expected=json.loads(z.read('checks.json'))
        require(sorted(z.namelist())==sorted([*expected,'checks.json','__main__.py']),'Invalid archive')
        for n,h in expected.items():
            p=root/n
            require(p.resolve().is_relative_to(root.resolve()),'Invalid file path')
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(z.read(n))
            require(digest(p)==h,'Damaged download: '+n)
            if n.endswith('.py'):compile(p.read_bytes(),n,'exec')

def run(*cmd):
    result=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
    if result.returncode:
        raise RuntimeError(result.stdout.strip()[-420:] or 'Command failed or cancelled: '+str(cmd[0]))
    return result.stdout

def admin(*cmd):
    if P('/usr/bin/pkexec').exists():
        return run('/usr/bin/pkexec',*cmd)
    require(sys.stdin.isatty(),'Open Setup in Terminal for authentication.')
    return run('/usr/bin/sudo',*cmd)

def missing(keys):
    pkgs=sorted(set(GTK.split()+[pkg for k in keys for pkg in DEPS.get(k,'').split()]))
    out=subprocess.run(['/usr/bin/dpkg-query','-W','-f=${Package} ${Status}\\n',*pkgs],capture_output=True,text=True).stdout
    return [pkg for pkg in pkgs if pkg+' install ok installed' not in out.splitlines()]

def dependencies(keys):
    packages=missing(keys)
    if packages:
        try:
            admin('/usr/bin/apt-get','--no-remove','-y','install',*packages)
        except RuntimeError as e:
            if not any(x in str(e) for x in ('Unable to locate package','Failed to fetch','404  Not Found')):
                raise
            admin('/usr/bin/apt-get','update')
            admin('/usr/bin/apt-get','--no-remove','-y','install',*packages)

def history():
    return json.loads(HISTORY.read_bytes()) if HISTORY.exists() else []

def save(batches):
    with tempfile.NamedTemporaryFile(dir=STORE,delete=False) as f:
        f.write(json.dumps(batches).encode())
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,HISTORY)

# Only the newly installed, inactive Study Shield service can be retired.
# Keep any pairing data in a root-owned archive outside the active location.
RETIRE="""
import os,sys,json,hashlib,subprocess,tempfile
from pathlib import Path
def check(ok):
    if not ok:sys.exit('Changed or active Study Shield preserved. Deactivate it first.')
owner=int(os.environ.get('PKEXEC_UID') or os.environ['SUDO_UID'])
check(owner>=1000)
app=Path('/opt/study-shield')
check(not app.is_symlink() and (app/'owner.conf').read_text()=='SHIELD_OWNER=%d\\n'%owner)
files=[app/f for f in ('study_shieldd.py','study_shield_ui.py','study_shield_totp.py','study_shield_qr.py','study-shield.png')]
files.extend([Path('/etc/systemd/system/study-shieldd.service'),Path('/usr/share/applications/study-shield.desktop')])
for f in files:
    check(not f.is_symlink() and hashlib.sha256(f.read_bytes()).hexdigest()==expected[f.name])
state=Path('/etc/study-shield')
def inactive():
    return not state.exists() or (not state.is_symlink() and json.loads((state/'state.json').read_bytes()).get('active') is False)
check(inactive())
def system(*args):subprocess.run(['/usr/bin/systemctl',*args],check=True)
system('stop','study-shieldd.service')
if not inactive():
    system('start','study-shieldd.service')
    sys.exit('Turn off Study Shield first.')
system('disable','study-shieldd.service')
for f in [app,*files[-2:],state]:
    if f.exists():
        backup=Path(tempfile.mkdtemp(prefix='.hexane-rollback-',dir=f.parent))
        f.rename(backup/f.name)
system('daemon-reload')
"""

# Copy only verified files into administrator-owned staging before execution.
SHIELD_INSTALL="""
import os,hashlib,sys,tempfile,subprocess
from pathlib import Path
uid=int(os.environ.get('PKEXEC_UID') or os.environ['SUDO_UID'])
if uid<1000:sys.exit('Use your desktop account.')
with tempfile.TemporaryDirectory(dir='/var/tmp') as stage:
    for name,h in expected.items():
        data=(Path(sys.argv[1])/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=h:sys.exit('Study Shield file changed.')
        (Path(stage)/name).write_bytes(data)
    subprocess.run(['/bin/bash',stage+'/install.sh'],cwd=stage,check=True,
                   env={'SUDO_UID':str(uid),'PATH':'/usr/sbin:/usr/bin:/sbin:/bin'})
"""

def install(k,r):
    require(not found(k),'Existing files preserved')
    if k in COMMAND:
        name,*args=COMMAND[k]
        run(PY,'-I',r/name,*args)
    elif k=='focus':
        DATA.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=DATA) as td:
            dest=P(td)/'focus'
            shutil.copytree(r/'focus',dest)
            dest.rename(PATHS[k][0])
    elif k=='study':
        hashes={p.name:digest(p) for p in (r/'study').iterdir()}
        admin(PY,'-I','-c','expected='+repr(hashes)+'\n'+SHIELD_INSTALL,r/'study')
    if k in ('pulse','synapse','focus'):
        paths=PATHS[k][:2] if k=='pulse' else PATHS[k]
        return [digest(p) if p.is_file() else None for p in paths]
    return []

def undo(k,r,marks):
    if k=='study':
        hashes={p.name:digest(p) for p in (r/'study').iterdir()}
        admin(PY,'-I','-c','expected='+repr(hashes)+'\n'+RETIRE)
    elif k in ('pulse','synapse','focus'):
        paths=PATHS[k][:len(marks)]
        for p,h in zip(paths,marks):
            require(not p.is_symlink() and (p.is_dir() if h is None else p.is_file() and digest(p)==h),'Changed path preserved: '+str(p))
        if k=='synapse':
            run('/usr/bin/systemctl','--user','disable','--now','synapse.service')
        # Same-filesystem moves retain changed data and private credentials.
        for p in paths:
            d=P(tempfile.mkdtemp(prefix='.hexane-rollback-',dir=p.parent))
            p.rename(d/p.name)
        if k=='synapse':run('/usr/bin/systemctl','--user','daemon-reload')
    else:
        run(PY,'-I',r/COMMAND[k][0],'--undo')

def apply(keys,rollback,progress):
    STORE.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (STORE/'setup.lock').open('a') as lock, tempfile.TemporaryDirectory() as td:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        r=P(td)
        progress(0,'Verifying the download…')
        unpack(r)
        batches=history()
        if rollback:
            require(batches,'No setup batch to undo.')
            batch=batches[-1]
            require(batch['build']==digest(BUNDLE),'Use the setup file that installed this batch.')
            keys=list(reversed(batch['items']))
        else:
            keys=[k for k in NAMES if k in keys and not found(k)]
            require(keys,'No new components selected.')
            require('voice' not in keys or 'jarvis' in keys or found('jarvis'),'Select JARVIS for voice support.')
            require(shutil.disk_usage(HOME).free > (300+1100*len(set(keys)&{'synapse','pulse','voice'}))*1024**2,'Free more disk space in your home folder.')
            progress(.04,'Checking system packages…')
            dependencies(keys)
            if 'core' in keys:run(PY,'-I',r/'core.pyz','--check')
            if 'synapse' in keys:run(PY,'-I',r/'synapse.pyz','--check')
            batch={'build':digest(BUNDLE),'items':{}}
            batches.append(batch)
        done=[]
        for i,k in enumerate(keys):
            name=NAMES[k][0]
            progress(.08+.91*i/len(keys),f'{i+1} / {len(keys)}    {name}…')
            try:
                if rollback:
                    undo(k,r,batch['items'][k])
                    del batch['items'][k]
                    if not batch['items']:batches.pop()
                else:
                    batch['items'][k]=install(k,r)
                save(batches)
            except Exception as ex:
                raise RuntimeError(f'{name} stopped. Completed steps were kept. Retry or use Undo.\n{ex}') from ex
            done.append(k)
        msg=('Undid last batch.' if rollback else 'Installed: '+', '.join(NAMES[k][0] for k in done)+'.')
        if 'focus' in done and not rollback:msg+=' Load unpacked in your browser: '+str(PATHS['focus'][0])
        if 'core' in done or 'jarvis' in done:msg+=' Sign out and back in once.'
        return msg

def gui():
    try:
        import gi
        gi.require_version('Gtk','3.0')
        from gi.repository import Gtk,GLib,Gdk
    except (ImportError,ValueError):
        print('Setup needs GTK 3. Authorize installation of its system bindings.',flush=True)
        dependencies([])
        os.execl(PY,PY,'-I',str(BUNDLE))
    require(Gtk.init_check()[0],'Open Terminal inside your Zorin desktop.')
    css=Gtk.CssProvider()
    css.load_from_data(b"""
    window { background-color:#121318; color:#F0F2F5; }
    label {color:#F0F2F5;}
    .brand {color:#C4CFE5;font-size:11px;font-weight:700;letter-spacing:2px;}
    .title {font-size:25px;font-weight:700;}
    .sub {font-size:13px;color:#9CA3AF;}
    .card {background:#1B1E26;border-radius:14px;padding:5px 12px;}
    checkbutton {padding:4px 2px;}
    checkbutton:hover {background:#292e37;border-radius:8px;}
    checkbutton:disabled label {color:#9099a8;}
    check {min-width:18px;min-height:18px;margin-right:10px;}
    check:checked, progressbar progress {background:#C4CFE5;color:#121924;border:none;}
    progressbar trough {background:#343844;border:none;}
    button {background:#252832;color:white;border:0;border-radius:10px;padding:10px 16px;
            box-shadow:none;text-shadow:none;}
    button.primary {background:#C4CFE5;color:#121318;font-weight:bold;}
    button:hover {background:#404655;}
    button.primary:hover {background:#E1E8F6;} button.primary label {color:#121318; font-weight:bold;}
    button:disabled {opacity:0.45;}
    
headerbar.moon label.title, window headerbar.moon .title {font-size:14px;font-weight:700;letter-spacing:0;}
window.hx button.nav.chosen {background:#C4CFE5;border-color:transparent;}
window.hx button.nav.chosen label, window.hx button.nav.chosen image, button.nav.active image {color:#121318;}
window.hx .bottom {border:none; padding-top:5px;}
window.hx button.tile {padding:10px;}
headerbar.moon {background:#1B1E26;color:#F0F2F5;border-bottom:1px solid #343844;box-shadow:none;padding:5px 9px;min-height:32px;}
headerbar.moon button.titlebutton {background:#343844;color:#F0F2F5;border:none;border-radius:9px;min-width:30px;min-height:30px;padding:0;margin:0 2px;box-shadow:none;text-shadow:none;}
headerbar.moon button.titlebutton:hover {background:#505666;}
headerbar.moon button.titlebutton.close:hover {background:#94364A;}
headerbar.moon button.titlebutton:active {background:#424959;}
headerbar.moon button.titlebutton image {color:#F0F2F5;}
""")
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,800)
    win=Gtk.Window(title='HEXANE Lunar Setup')
    moon_bar = Gtk.HeaderBar(title=win.get_title(), show_close_button=True)
    moon_bar.get_style_context().add_class('moon')
    moon_bar.set_decoration_layout(':minimize,maximize,close')
    win.set_titlebar(moon_bar)
    moon_bar.show()
    win.set_default_size(640,660)
    win.set_position(Gtk.WindowPosition.CENTER)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10,margin=22)
    win.add(box)
    def label(text,style='sub'):
        l=Gtk.Label(label=text,xalign=0)
        l.get_style_context().add_class(style)
        return l
    def add(widget):box.pack_start(widget,False,False,0)
    add(label('HEXANE     /     LUNAR                                     2026.12.30.4 Moon Grey R2','brand'))
    add(label('Choose your desktop','title'))
    add(label('Existing apps are protected. Missing packages may require your password.'))
    scroll=Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    box.pack_start(scroll,True,True,0)
    card=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
    card.get_style_context().add_class('card')
    scroll.add(card)
    toggles={}
    for k,(name,desc) in NAMES.items():
        cb=Gtk.CheckButton()
        v=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        title=label(name,'name')
        v.add(title)
        v.add(label(desc))
        cb.add(v)
        card.pack_start(cb,False,False,0)
        toggles[k]=(cb,title)
    progress=Gtk.ProgressBar()
    add(progress)
    msg=label('Select the apps you want, then review the installation.')
    msg.set_line_wrap(True)
    msg.set_max_width_chars(70)
    msg.set_selectable(True)
    add(msg)
    row=Gtk.Box(spacing=8)
    add(row)
    back=Gtk.Button(label='Undo last install')
    close=Gtk.Button(label='Close')
    start=Gtk.Button(label='Review install')
    start.get_style_context().add_class('primary')
    row.pack_start(back,False,False,0)
    row.pack_end(start,False,False,0)
    row.pack_end(close,False,False,0)
    busy=False
    def selected():
        return [k for k,(cb,_) in toggles.items() if cb.get_active() and cb.get_sensitive()]
    def change(*_):
        toggles['voice'][0].set_sensitive(not found('voice') and (found('jarvis') or toggles['jarvis'][0].get_active()))
        start.set_sensitive(bool(selected()))
    def refresh(initial=False):
        for k,(cb,title) in toggles.items():
            keep=found(k)
            title.set_text(NAMES[k][0]+('    ·    Existing files' if keep else ''))
            cb.set_sensitive(not keep)
            if initial or keep:cb.set_active(k in DEFAULT and not keep)
        back.set_sensitive(bool(history()))
        change()
    for cb,_ in toggles.values():cb.connect('toggled',change)
    def update(value,text):
        progress.set_fraction(value)
        msg.set_text(text)
        return False
    def finish(ok,text):
        nonlocal busy
        busy=False
        row.set_sensitive(True)
        card.set_sensitive(True)
        refresh()
        update(1 if ok else 0,text if len(text)<=160 else ('Setup complete. See report.' if ok else 'Setup paused. See report.'))
        if len(text)>160:
            alert=Gtk.MessageDialog(transient_for=win,modal=True,message_type=Gtk.MessageType.INFO if ok else Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.CLOSE,text='Setup report')
            alert.format_secondary_text(text)
            alert.run()
            alert.destroy()
        return False
    def begin(button,rollback):
        nonlocal busy
        keys=list(reversed(history()[-1]['items'])) if rollback else selected()
        detail=', '.join(NAMES[k][0] for k in keys)
        if rollback:
            detail+='\n\nClose these apps first. Package dependencies, local data and downloads are retained. Deactivate Study Shield before undoing it.'
        else:
            packages=missing(keys)
            if packages:detail+='\n\nSystem packages and their dependencies: '+', '.join(packages)
            if set(keys)&{'pulse','synapse','voice'}:detail+='\n\nInternet required for Python packages or speech models.'
            if 'study' in keys:detail+='\n\nStudy Shield adds a root service. Activation is manual and can close other apps without saving.'
            detail+='\n\nClose Settings and companion apps. If a step fails, completed steps stay installed until you choose Undo.'
        dialog=Gtk.MessageDialog(transient_for=win,modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.CANCEL,text='Undo these changes?' if rollback else 'Install these components?')
        dialog.add_button('Undo' if rollback else 'Install',Gtk.ResponseType.OK)
        dialog.format_secondary_text(detail)
        ok=dialog.run()==Gtk.ResponseType.OK
        dialog.destroy()
        if not ok:return
        busy=True
        row.set_sensitive(False)
        card.set_sensitive(False)
        def worker():
            try:
                result=apply(keys,rollback,lambda v,t:GLib.idle_add(update,v,t))
                GLib.idle_add(finish,True,result)
            except Exception as e:GLib.idle_add(finish,False,str(e))
        threading.Thread(target=worker).start()
    start.connect('clicked',begin,False)
    back.connect('clicked',begin,True)
    close.connect('clicked',lambda *_:win.close())
    win.connect('delete-event',lambda *_:busy)
    win.connect('destroy',lambda *_:Gtk.main_quit())
    refresh(True)
    win.show_all()
    Gtk.main()

if __name__=='__main__':
    try:
        if sys.argv[1:]==['--check']:
            with tempfile.TemporaryDirectory() as d:
                unpack(P(d))
                run(sys.executable,'-I',P(d)/'core.pyz','--list')
                run(sys.executable,'-I',P(d)/'synapse.pyz','--check')
                print('Verified Lunar Setup 2026.12.30.4 Moon Grey R2')
        elif sys.argv[1:]==['--repair']:
            require(os.getuid()!=0,'Run as your desktop user without sudo.')
            with tempfile.TemporaryDirectory() as d:
                unpack(P(d))
                print(run(PY,'-I',P(d)/'core.pyz','--repair').strip())
        elif len(sys.argv)==3 and sys.argv[1]=='--terminal' and sys.argv[2] in ('--check','--apply','--undo'):
            require(os.getuid()!=0,'Run as your desktop user without sudo.')
            with tempfile.TemporaryDirectory() as d:
                unpack(P(d))
                print(run(PY,'-I',P(d)/'app_glass.py',sys.argv[2]).strip())
        elif len(sys.argv)==1:
            require(os.getuid()!=0,'Run as your desktop user without sudo.')
            gui()
        else:sys.exit('Run without options for graphical setup, or --check for offline verification or --repair for an existing Lunar desktop.')
    except Exception as e:sys.exit('Lunar Setup: '+str(e))
