"""HEXANE Lunar • offline per-user desktop kit for Zorin 18 / GNOME 46.
Use only your own trusted copies. A .pyz contains executable code.
--pack makes a new private installer. --install targets a fresh account.
--tidy archives loose .py files from Downloads. --untidy reverses the last batch.
--help shows this guide. --list verifies and lists the archive with Python alone.
--check verifies the bundle and checks desktop prerequisites.
--repair updates supported managed installs in place.
--install-pulse installs only Hexane Pulse Apex RC3, leaving Lunar untouched.
--install-with-pulse installs Lunar first, then Pulse on a fresh account.
Pulse requires internet and python3-venv. Lunar --undo leaves Pulse installed.
--install applies Lunar offline. --undo rolls back this install.
Desktop operations require PyGObject and a Zorin 18 GNOME 46 session.
"""
import sys,os,time,stat,zipfile,hashlib,json,subprocess,platform,shutil,fcntl,tempfile,re,base64
from pathlib import Path as P
def init_desktop():
    """Resolve user paths only for commands that need the desktop."""
    global GLib, Gio, HOME, D, C, S, E, I, L, B
    try:
        from gi.repository import GLib, Gio
    except (ImportError, ValueError) as exc:
        raise RuntimeError(
            'Requires PyGObject (python3-gi) and a Zorin 18 GNOME 46 session. '
            'Try /usr/bin/python3 on Zorin. Use --list to inspect the archive offline.'
        ) from exc
    HOME=P.home()
    D=P(GLib.get_user_data_dir());C=P(GLib.get_user_config_dir());S=P(GLib.get_user_state_dir())
    E=D/'gnome-shell/extensions';I=D/'icons/Hexane-Lunar';L=S/'hexane-lunar/selene-v1'
    B=S/'hexane-lunar-installer/rollback.json'

T='zorin-taskbar@zorinos.com'
V='@hexane.local'
ORDER=[n+V for n in 'lunar hide-night-light-tile synapse-native study-shield-entry orbit-power lunar-popup-flow lunar-perseids lunar-tile-order moon-grey quick-colours lunar-motion'.split()]
FIX={'settings':('data', 'hexane-settings/settings.py'),'prefs':('config', 'hexane-settings/lunar.json'),'profiles':('config', 'hexane-settings/profiles-v3.json'),'recovery':('data', 'hexane-recovery/recovery.py'),'css3':('config', 'gtk-3.0/gtk.css'),'css4':('config', 'gtk-4.0/gtk.css'),'launch':('data', 'applications/com.hexane.Settings.desktop'),'recover':('data', 'applications/com.hexane.Recovery.desktop')}
SC={'lunar':'hexane-lunar','orbit-power':'hexane-orbit','lunar-motion':'hexane-lunar-motion','quick-colours':'hexane-quick-colours','task':'zorin-taskbar'}
TASK='panel-position panel-positions panel-size panel-sizes panel-lengths panel-element-positions panel-element-positions-monitors-sync dot-style-focused dot-style-unfocused show-window-previews window-preview-size trans-use-custom-opacity trans-panel-opacity trans-use-dynamic-opacity'
KEY={'task':TASK.split(),'interface':'cursor-theme enable-animations color-scheme'.split(),'shell':['enabled-extensions','disabled-extensions']}
PAT=re.compile(rb'/\* Hexane Lunar v1 - start \*/.*?/\* Hexane Lunar v1 - end \*/|/\* HEXANE Moon Grey start \*/.*?/\* HEXANE Moon Grey end \*/',re.S)
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest() if b is not None else None
def component(n):
    """Validate the archive name without accessing the user profile."""
    if n in FIX:return FIX[n]
    parts=n.split('/')
    need(all(re.fullmatch('[a-zA-Z0-9_.@+-]+',x) and x not in ('.','..') for x in parts),'Invalid name '+n)
    if parts[0]=='ext' and len(parts)>=3 and parts[1] in ORDER:return 'ext', P(*parts[1:])
    if n.startswith('icons/'):return 'icons', P(*parts[1:])
    if n in ['selene/render','selene/moon.c','selene/relief']:return 'selene', parts[-1]
    raise ValueError('Unknown component '+n)
def path(n):
    root, relative = component(n)
    return {'data': D, 'config': C, 'ext': E, 'icons': I, 'selene': L}[root] / relative
def guard(p):
    need(not any(x.is_symlink() for x in (p,*p.parents)),'Link preserved at '+str(p))
    x=p
    while not x.exists():x=x.parent
    need(x.stat().st_uid==os.getuid(),'Not owned by this account: '+str(x))
def read(p):
    guard(p)
    if not p.exists():return None
    need(p.is_file() and p.stat().st_size<=64000000,'Unexpected file '+str(p))
    return p.read_bytes()
def write(p,v):
    guard(p)
    if v is None:p.unlink(missing_ok=True);return
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        tmp=P(f.name)
        try:
            f.write(v);f.flush();os.fsync(f.fileno());f.close()
            tmp.chmod((p.stat().st_mode&0o777) if p.exists() else (0o700 if p==L/'render' else 0o600))
            os.replace(tmp,p)
        finally:tmp.unlink(missing_ok=True)
def ids(files):return [u for u in ORDER if 'ext/'+u+'/metadata.json' in files]
def validate(files,config):
    present=ids(files)
    need('lunar'+V in present and all(k in files for k in ['settings','prefs']),'Missing core Lunar components.')
    need(set(config['enabled'])<=set(present),'Unrecognised extension list.')
    for u in present:
        pre='ext/'+u+'/'
        meta=json.loads(files[pre+'metadata.json'])
        for key in ('name','description'):
            need(isinstance(meta.get(key),str) and meta[key].strip(),f'Missing {key} in {u}/metadata.json')
        need(meta['uuid']==u and '46' in meta['shell-version'] and pre+'extension.js' in files,'Incompatible extension '+u)
    for n,v in files.items():
        if n in ('NOTICE',PULSE):continue
        component(n)
        if n in ['settings','recovery'] or n.endswith('.py'):compile(v,n,'exec')
        if n in ('prefs','profiles'):need(isinstance(json.loads(v),dict),'Invalid '+n)
        if n.startswith('css'):need(not PAT.sub(b'',v).strip(),'Unrelated GTK rules in bundle.')
    if json.loads(files['prefs']).get('moon') and b'def selene(' in files.get('ext/lunar'+V+'/studio.py',b''):
        need('selene/render' in files and 'selene/relief' in files,'Missing lunar terrain.')
def load(p):
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        need(len(names)==len(set(names)) and sum(x.file_size for x in z.infolist())<128*1024**2,'Invalid package size.')
        info=json.loads(z.read('manifest.json'));main=z.read('__main__.py')
        need(info['format']==1 and sha(main)==info['program'] and set(names)=={'manifest.json','__main__.py'}|set(info['files']),'Installer file list mismatch.')
        files={n:z.read(n) for n in info['files']}
        for n,b in files.items():need(sha(b)==info['files'][n],'Damaged file '+n)
    validate(files,info['config'])
    return main,files,info
def bundle(dest,main,files,config,label):
    validate(files,config)
    info=dict(format=1,program=sha(main),version=time.strftime('%Y.%m.%d-%H%M%S')+' '+label,files={n:sha(v) for n,v in files.items()},config=config)
    dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as f:tmp=P(f.name)
    try:
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
            z.writestr('__main__.py',main);z.writestr('manifest.json',json.dumps(info,indent=2))
            for k,v in files.items():z.writestr(k,v)
        load(tmp)
        with tmp.open('rb') as f:os.fsync(f.fileno())
        os.link(tmp,dest)
    finally:tmp.unlink(missing_ok=True)
    print('Verified',len(files),'files and',len(ids(files)),'extensions.');print(dest)
def schema(n,folder=None):
    src=Gio.SettingsSchemaSource.get_default()
    if n in SC:
        ident='org.gnome.shell.extensions.'+SC[n]
        if n=='task':
            folder=next((P(d)/'gnome-shell/extensions'/T/'schemas' for d in [D,*GLib.get_system_data_dirs()] if (P(d)/'gnome-shell/extensions'/T/'schemas/gschemas.compiled').is_file()),None)
        elif not folder:folder=E/(n+V)/'schemas'
        if folder and (folder/'gschemas.compiled').is_file():src=Gio.SettingsSchemaSource.new_from_directory(str(folder),src,False)
    else:ident={'shell':'org.gnome.shell','interface':'org.gnome.desktop.interface','background':'org.gnome.desktop.background','screen':'org.gnome.desktop.screensaver'}[n]
    obj=src.lookup(ident,True)
    need(obj is not None,'Missing settings schema '+ident)
    return Gio.Settings.new_full(obj,None,None)
def compile_schemas(files, *, offline=False):
    objects={}
    for name,short in SC.items():
        if name=='task' or name+V not in ids(files):continue
        pre='ext/'+name+V+'/schemas/'
        with tempfile.TemporaryDirectory() as tmp:
            for k,v in list(files.items()):
                if k.startswith(pre) and k.endswith('.gschema.xml'):(P(tmp)/P(k).name).write_bytes(v)
            compiler = '/usr/bin/glib-compile-schemas'
            if not P(compiler).is_file():
                compiler = shutil.which('glib-compile-schemas') if offline else None
            need(compiler, 'Schema checks require glib-compile-schemas.')
            subprocess.run([compiler,'--strict',tmp],check=True)
            if not offline:
                objects[name]=schema(name,P(tmp))
            files[pre+'gschemas.compiled']=(P(tmp)/'gschemas.compiled').read_bytes()
    return objects
def pack(main,base):
    need(path('settings').is_file() and (E/('lunar'+V)/'extension.js').is_file(),'No installed Lunar desktop found.')
    files={'NOTICE':base.get('NOTICE',b'Lunar')}
    if PULSE in base:files[PULSE]=base[PULSE]
    for n in ('prefs','settings','profiles','recovery','selene/render','selene/relief','selene/moon.c','css3','css4'):
        b=read(path(n))
        if b is None:continue
        if n.startswith('css'):
            b=b'\n'.join(PAT.findall(b))
            if not b:continue
        files[n]=b
    for root,prefix in [(I,'icons/')]+[(E/u,'ext/'+u+'/') for u in ORDER]:
        guard(root)
        if not root.exists():continue
        for p in root.rglob('*'):
            if '__pycache__' in p.parts:continue
            guard(p)
            if p.is_dir():continue
            rel=p.relative_to(root).as_posix()
            if root==I:
                if not (rel=='index.theme' or rel.startswith('cursors/')):continue
            elif not (rel=='metadata.json' or rel.endswith(('.gschema.xml','.js','.css','.py','.svg','.wav','.png'))):continue
            files[prefix+rel]=read(p)
    shell=schema('shell')
    defaults={}
    for name in ['interface',*SC]:
        if name not in KEY and name+V not in ids(files):continue
        s=schema(name);keys=s.props.settings_schema.list_keys()
        defaults[name]={k:s.get_value(k).unpack() for k in KEY.get(name,keys) if k in keys and k!='preview'}
    if defaults['interface'].get('cursor-theme')!='Hexane-Lunar':defaults['interface'].pop('cursor-theme',None)
    active=[u for u in shell.get_strv('enabled-extensions') if u in ids(files) and u not in shell.get_strv('disabled-extensions')]
    need('lunar'+V in active,'Lunar is disabled. Enable it before packing.')
    compile_schemas(files.copy())
    dest=HOME/'Lunar-Backups'/time.strftime('Lunar-%Y%m%d-%H%M%S.pyz')
    guard(dest)
    bundle(dest,main,files,dict(enabled=active,prefs=defaults),'Personal')
    print('Private installer. Keep another copy off this drive. Desktop unchanged.')
def launcher(key):
    title,icon,flag=('Settings','preferences-system-symbolic','--open') if key=='settings' else ('Recovery','drive-harddisk-symbolic','--gui')
    text=str(path(key))
    need(not any(c in text for c in '\n\r"\\$`'),'Unsupported launcher path.')
    return ('[Desktop Entry]\nType=Application\nName=HEXANE '+title+'\nIcon='+icon+'\nCategories=Settings;Utility;\nTerminal=false\nExec=/usr/bin/python3 -I "'+text.replace('%','%%')+'" '+flag+'\n').encode()
def val(s,k):
    v=s.get_user_value(k)
    return None if v is None else v.print_(True)
def variant(s,k,v):
    if v is None:return None
    t=s.get_value(k).get_type()
    obj=GLib.Variant.parse(t,v,None,None)
    need(s.props.settings_schema.get_key(k).range_check(obj),'Unsupported value for '+k)
    return obj
def assign(s,k,v):
    if v is None:s.reset(k)
    else:need(s.set_value(k,variant(s,k,v)),'Failed to set '+k)
def transaction(changes,prefs):
    written=[];applied=[]
    try:
        for p,b,c in changes:
            need(read(p)==b,'File changed during installation: '+str(p))
            write(p,c);written.append((p,b,c));need(read(p)==c,'Could not verify '+str(p))
        for s,k,b,c in prefs:
            need(val(s,k)==b,'Concurrent change to '+k)
            applied.append((s,k,b,c));assign(s,k,c)
        Gio.Settings.sync()
        for s,k,b,c in prefs:need(val(s,k)==c,'Setting was not saved: '+k)
    except BaseException:
        bad=[]
        for s,k,b,c in reversed(applied):
            try:
                if val(s,k)==c:assign(s,k,b)
            except Exception:bad.append(k)
        Gio.Settings.sync()
        for p,b,c in reversed(written):
            try:
                if read(p)==c:write(p,b)
                else:bad.append(str(p))
            except Exception:bad.append(str(p))
        if bad:raise RuntimeError('Incomplete rollback: '+str(bad)+'. Keep '+str(B))
        raise
def check_env():
    need(platform.machine()=='x86_64','Requires x86-64 Zorin.')
    need(P('/usr/bin/gnome-shell').is_file() and re.search(r'\b46\.',subprocess.check_output(['/usr/bin/gnome-shell','--version'],text=True)),'Requires GNOME Shell 46 on Zorin 18.')
    try:
        import gi, cairo
        gi.require_version('Gtk','3.0')
        from gi.repository import Gtk,GdkPixbuf
    except (ImportError, ValueError) as exc:
        raise RuntimeError('Requires GTK 3, Pycairo and GdkPixbuf on Zorin 18.') from exc
    need(not schema('shell').get_boolean('disable-user-extensions'),'User extensions are globally disabled.')
    schema('task')
def install(files,config,version):
    need(not read(B),'Existing installer record. Use --undo before reinstalling.')
    need(not read(S/'hexane-lunar/studio-v2.json'),'Existing Lunar appearance state. Preserved.')
    for u in ids(files):
        folder=E/u;guard(folder)
        if folder.exists():need(not any(x.is_file() or x.is_symlink() for x in folder.rglob('*')),'Existing extension preserved: '+u)
    if 'icons/index.theme' in files and I.exists():need(not any(x.is_file() for x in I.rglob('*')),'Existing cursor theme preserved.')
    objects=compile_schemas(files)
    for name in KEY:objects[name]=schema(name)
    files.pop('NOTICE',None)
    files['launch']=launcher('settings')
    if 'recovery' in files:files['recover']=launcher('recovery')
    changes=[];records={}
    for n,c in files.items():
        p=path(n);b=read(p)
        if n.startswith('css'):
            need(not PAT.search(b or b'') and len(b or b'')<2000000,'Existing GTK customisations preserved.')
            c=(b or b'')+b'\n'+c+b'\n'
        elif b==c:continue
        elif b is not None:raise ValueError('Existing file preserved: '+str(p))
        changes.append((p,b,c));records[n]=[None if b is None else base64.b64encode(b).decode(),sha(c)]
    prefs=[];history=[]
    settings=config['prefs']
    shell=objects['shell'];enabled=config['enabled']
    need(T in shell.get_strv('enabled-extensions') and T not in shell.get_strv('disabled-extensions'),'Select a Zorin desktop layout with Zorin Taskbar first.')
    settings['shell']={k:[u for u in shell.get_strv(k) if u not in ids(files)]+(enabled if k=='enabled-extensions' else []) for k in ['disabled-extensions','enabled-extensions']}
    for name,vals in settings.items():
        s=objects[name]
        for k,v in vals.items():
            need(k!='preview' and (name not in KEY or k in KEY[name]),'Unexpected setting '+k)
            if not s.props.settings_schema.has_key(k):continue
            if k=='palette':v=tuple(v)
            if s.get_value(k).unpack()==v:continue
            new=GLib.Variant(s.get_value(k).get_type_string(),v).print_(True)
            variant(s,k,new);need(s.is_writable(k),'Locked preference '+k)
            old=val(s,k);history.append([name,k,old,new]);prefs.append((s,k,old,new))
    info=dict(version=version,files=records,settings=history,roots=[str(p) for p in (C,D,S)],extensions=ids(files))
    need(shutil.disk_usage(HOME).free>128*1024**2,'Free 128 MiB first.')
    transaction([(B,None,json.dumps(info).encode())]+changes,prefs)
    print('Installed',version,'·',len(enabled),'extensions enabled. Sign out and back in once.')
# Only migrate the shipped files from the first offline-capable build.
DISPLAY_BASE = {
    "ext/hide-night-light-tile@hexane.local/metadata.json": "63424763335b1edde16e44f33faab45dcd52507ac6a31db79fd41d2273e2243d",
    "ext/lunar-perseids@hexane.local/metadata.json": "e8e8a4da4e80fcc0c247ac61da53f0ae59d5bfbef74e27e90cf341b12a794051",
    "ext/lunar-popup-flow@hexane.local/metadata.json": "d5a0359eef2def095339076259e33caa3f3851361f52d8a596348ac787bcac5d",
    "ext/lunar-tile-order@hexane.local/metadata.json": "adcfb112e9ac8abfbc793e81818f92cd04d3db8fdc7a92b253448093bc7791e8",
    "ext/moon-grey@hexane.local/metadata.json": "cb7cfeec81ab268d3e46e59c143c49e8f79856b194422956323d4ef99fb0f9db",
    "ext/study-shield-entry@hexane.local/metadata.json": "8967abe4a9539745923865e5552465d80fce508a42e9ba7036ef9a0c0c9f03a2",
    "css3": "9bfa33f4d30337ac774b83515055498514bdd6834b90dd1450ada7cb917064b6",
    "css4": "e6d178314c5e19925afc0173e7583eb441123158046d63df30187141d09d8518",
    "ext/lunar@hexane.local/glass.js": "b124b49fbc185c05dab10c87b14aba2be77b6c54931f448edd50111e59ec000a"
}

DISPLAY_DEC30 = {
    "ext/lunar-motion@hexane.local/extension.js": "f75c41236402f21bc94b598f5c9aaf3ba9281edca6898c0a48176a01ea6fc33f",
    "ext/lunar-popup-flow@hexane.local/extension.js": "ca189aa09383bffd98e33d1f6084c991b6943fc5cac33abe144cee3b74bba3ea",
    "ext/lunar@hexane.local/stylesheet.css": "9b9eafc0243fbd2cfe5f40112c31c2f8f3410de809ac8ff697cf777b8b8349c1",
    "ext/lunar@hexane.local/glass.js": "75ca47b4b173a10f90402130c2020b62b66153ae3ad28c25e49de746320563db",
    "ext/lunar@hexane.local/studio.py": "bddea343eebfed0640cff1a213de9b3f26a92891b3e3f403c2db03dc77944214"
}
TRIAL_GLASS = '35dbcbe4c60017ed6f548d1dda7efa8e97a0b30f33639a852e0156cb2deae8d3'

# Only accept exact shipped display payloads, including the VM previews.
DISPLAY_LIGHT = {
    "ext/lunar@hexane.local/desk.js": [
        "9220c71a42ce6e440b8ca50b70e61aeb69af2af5b86be25bf6a5d56924c60afe",
        "9c5652af3294c35bdf62680171c1b4666582bf6a9141fe4f3fe9b52819e63319"
    ],
    "ext/lunar@hexane.local/glass.js": [
        "dedcfb35c3cb72b62c881b29cb7194402835c108522dd79979701f747a031aa6",
        "b95e21bcc684c1df579dad1d6a550a2b8b102423d490f66d1418d7a4f346f17d",
        "9518e19a1759c0e26dea1b44121ba9b2adcd9201f9b7840eb2f2fa6930b3dbc1"
    ],
    "ext/moon-grey@hexane.local/extension.js": [
        "d2cb044e9d5ce2dd27cf2e8e3282820cb3f4ae1b455d2d808d7c97fb580cdc17",
        "53b27413a467bea6b0e023c3370bc161d09f6aef895d93f2da41b9f8f17cdcc8"
    ],
    "ext/moon-grey@hexane.local/stylesheet.css": [
        "36950b1c2bf5ed16d347d353a5c2199a27860571c4666859ef6c796d4bf598b8",
        "bd177b9cfa9456672e0bb89bcedac8b7a5edc4cb04b2b8a592eb6acd123984f8",
        "f3c29da7c3aa0fda8ec75f34250744df24df868bdf91026a18b65dbced88a65b"
    ],
    "ext/quick-colours@hexane.local/extension.js": [
        "2635c2fa96280b865378eb541b164402533dfc94e6c8bf4bf419a271e6676316",
        "a63ea56487ae132ffa607469fa98bcbd986dc7dc47f28c382bcbf903672fc634"
    ]
}

def repair(files,version):
    raw=read(B)
    need(raw,'No Lunar installation record. Use --install on a fresh Zorin account.')
    m=json.loads(raw)
    need(m['roots']==[str(p) for p in (C,D,S)],'Different install location.')
    need(version=='2026.12.30.4' and m['version'] in ('2026.12.29.1','2026.12.29.2','2026.12.30.1','2026.12.30.3',version),
         'Unsupported Lunar version for display repair.')
    changes=[]
    sources = {n:hashes[0] for n,hashes in DISPLAY_LIGHT.items()}
    sources.update(DISPLAY_DEC30)
    if m['version'].startswith('2026.12.29.'):
        sources.update(DISPLAY_BASE)
    for n,base in sources.items():
        p=path(n)
        current=read(p)
        need(current and n in m['files'],'Missing managed component '+n)
        before,expected=m['files'][n]
        target=files[n]
        if n in ('css3','css4'):
            prefix=(base64.b64decode(before) if before is not None else b'')+b'\n'
            target=prefix+target+b'\n'
            if current!=target:
                need(current.startswith(prefix) and current.endswith(b'\n') and
                     sha(current[len(prefix):-1])==base,'Edited stylesheet preserved: '+n)
        elif current!=target:
            known=sha(current)==base or sha(current) in DISPLAY_LIGHT.get(n,())
            if n=='ext/lunar@hexane.local/glass.js':
                known=known or sha(current) in (DISPLAY_DEC30[n],TRIAL_GLASS)
            if n.endswith('/metadata.json'):
                # Accept the exact temporary description=name workaround too.
                original=json.loads(target)
                original['description']=original['name']
                known=known or current==(json.dumps(original,indent=2)+'\n').encode()
            need(known,'Edited file preserved: '+n)
        if current==target and expected==sha(target):continue
        changes.append((p,current,target))
        m['files'][n][1]=sha(target)
    if not changes and m['version']==version:
        print('Display repair already applied.')
        return
    m['version']=version
    transaction(changes+[(B,raw,json.dumps(m).encode())],[])
    print('Display repair applied. Sign out and back in once.' if changes else 'Display files current. Install record updated.')

def undo():
    need(not (C/'systemd/user/hexane-pulse-stats.service').exists(),'Stop tracking under HEXANE Settings → PULSE → Stats for Nerds before removing Lunar.')
    raw=read(B);need(raw,'No installation by this kit found.')
    m=json.loads(raw);need(m['roots']==[str(p) for p in (C,D,S)],'Different install location.')
    prefs=[];changes=[]
    for name,k,old,current in reversed(m['settings']):
        s=schema(name);live=val(s,k)
        if name=='shell' and live!=current:
            other=[u for u in s.get_strv(k) if u not in m['extensions']]
            orig=variant(s,k,old)
            orig=orig.unpack() if orig is not None else s.get_default_value(k).unpack()
            old=GLib.Variant('as',other+[u for u in orig if u in m['extensions']]).print_(True)
        elif live!=current:continue
        prefs.append((s,k,live,old))
    marker=S/'hexane-lunar/studio-v2.json';state=read(marker)
    if state:
        groups={'org.gnome.desktop.background':'background','org.gnome.desktop.screensaver':'screen','org.gnome.desktop.interface':'interface'}
        for tag,(before,after) in json.loads(state).items():
            group,key=tag.split('/')
            if group not in groups or key not in ('picture-uri','picture-uri-dark','font-name','accent-color'):continue
            obj=schema(groups[group])
            if obj.props.settings_schema.has_key(key) and obj.get_string(key)==after:
                prefs.append((obj,key,val(obj,key),None if before is None else GLib.Variant('s',before).print_(True)))
        changes.append((marker,state,None))
    for n,(before,expected) in m['files'].items():
        p=path(n);b=read(p)
        if b is None:continue
        if sha(b)!=expected:
            if n in ('prefs','profiles'):print('Keeping edited preferences:',p);continue
            raise ValueError('Edited file preserved. Undo stopped before changes: '+str(p))
        changes.append((p,b,None if before is None else base64.b64decode(before)))
    need(all(s.is_writable(k) for s,k,_,_ in prefs),'A preference is locked.')
    # Reverse settings before removing extension files.
    transaction([],prefs)
    try:transaction(changes+[(B,raw,None)],[])
    except BaseException:
        transaction([],[(s,k,c,b) for s,k,b,c in reversed(prefs)]);raise
    for folder in [*(E/u for u in m['extensions']),I,L]:
        if not folder.exists():continue
        for child in [*sorted(folder.rglob('*'),reverse=True),folder]:
            if child.is_dir() and not child.is_symlink():
                try:child.rmdir()
                except OSError:pass
    print('Restored prior settings. Generated images, caches and personal profiles are retained. Sign out and back in once.')
def tidy(undo=False):
    folder=HOME/'Downloads'
    guard(folder)
    need(folder.is_dir(),'No Downloads folder found.')
    archive=folder/'Python Archive';guard(archive)
    def eligible(p):
        return not p.name.startswith('.') and p.suffix.lower()=='.py' and not p.is_symlink() and p.is_file() and p.stat().st_uid==os.getuid()
    if undo:
        batches=sorted((p for p in archive.glob('Lunar-*') if not p.is_symlink() and p.is_dir() and re.fullmatch(r'Lunar-\d{8}-\d{6}-\d+',p.name) and (p/'.batch').is_file()),reverse=True)
        need(batches,'No Downloads cleanup to undo.')
        batch=batches[0];guard(batch)
        names=json.loads(read(batch/'.batch'))
        need(type(names)==list and all(type(n)==str and P(n).name==n for n in names),'Invalid file list.')
        todo=[batch/n for n in names if eligible(batch/n)]
        target=folder
    else:
        # Preserve scripts explicitly used by local launchers and user services.
        refs=[]
        for parent,pattern in [(C/'autostart','*.desktop'),(D/'applications','*.desktop'),(C/'systemd/user','*.service'),(D/'systemd/user','*.service')]:
            for f in parent.glob(pattern):
                if not f.is_symlink() and f.is_file() and f.stat().st_size<256000:
                    refs.append(f.read_text(errors='replace'))
        todo=[]
        for p in folder.iterdir():
            if eligible(p):
                if any(p.name in line for line in refs):print('Kept referenced script:',p.name)
                else:todo.append(p)
        if not todo:print('No loose Python scripts to move.');return
        batch=archive/(time.strftime('Lunar-%Y%m%d-%H%M%S-')+str(time.time_ns()%1000000000).zfill(9))
        batch.mkdir(parents=True,mode=0o700)
        write(batch/'.batch',json.dumps([p.name for p in todo]).encode())
        target=batch
    count=0;issues=0
    for src in todo:
        dst=target/src.name
        try:
            # Link first so a same-name destination can never be overwritten.
            os.link(src,dst,follow_symlinks=False)
            if not eligible(src) or not os.path.samestat(src.lstat(),dst.lstat()):raise OSError('File changed')
            src.unlink();count+=1
        except OSError as e:
            issues+=1;print('Kept',src.name,str(e))
    if undo and not issues:
        (batch/'.batch').unlink()
        try:batch.rmdir()
        except OSError:pass
    print('Restored' if undo else 'Archived',count,'scripts in',target)

PULSE='Hexane-Pulse-Apex.pyz'

def install_pulse(payload):
    need(os.getuid()!=0,'Run as your desktop user without sudo.')
    need(payload,'This archive has no Pulse installer.')
    with tempfile.TemporaryDirectory() as folder:
        app=P(folder)/PULSE
        app.write_bytes(payload)
        result=subprocess.run([sys.executable,'-I',str(app),'--install-only'])
        need(result.returncode==0,'Pulse setup failed. Check python3-venv and network access, then retry --install-pulse.')

def run():
    args=sys.argv[1:]
    if args in ([],['-h'],['--help']):print(__doc__);return
    if args in (['--tidy'],['--untidy']):
        need(os.getuid()!=0,'Run as your desktop user without sudo.')
        init_desktop()
        tidy(args==['--untidy'])
        return
    clean='--tidy' in args
    if clean:
        need(args==['--pack','--tidy'],'Use --pack --tidy or --tidy alone.');args=['--pack']
    need(args in ([],['--check'],['--pack'],['--install'],['--undo'],['--repair'],['--list'],['--install-pulse'],['--install-with-pulse']),'Use --help for options.')
    main,files,info=load(P(sys.argv[0]))
    print('Lunar ·',info['version'])
    if args==['--list']:print('\n'.join(sorted(files)));return
    if args==['--install-pulse']:
        return install_pulse(files.get(PULSE))
    with_pulse=args==['--install-with-pulse']
    if with_pulse:need(PULSE in files,'Pulse is missing from this archive.')
    init_desktop()
    need(os.getuid()!=0,'Run as your desktop user without sudo.')
    fd=os.open(HOME,os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args==['--undo']:undo();return
        if args==['--pack']:
            pack(main,files)
            if clean:tidy()
            return
        pulse=files.pop(PULSE,None)
        if args==['--repair']:repair(files,info['version']);return
        check_env()
        if args==['--check']:
            compile_schemas(files)
            print('Package verified ·',len(files),'files. GNOME and schema checks passed.');return
        install(files,info['config'],info['version'])
    finally:os.close(fd)
    if with_pulse:
        print('Lunar installed. Starting separate Pulse installation.',flush=True)
        install_pulse(pulse)
if __name__=='__main__':
    try:run()
    except Exception as e:sys.exit('Lunar · '+str(e))
