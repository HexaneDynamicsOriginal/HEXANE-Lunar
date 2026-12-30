#!/usr/bin/python3
"""HEXANE JARVIS | on-demand Zorin launcher, local tools and isolated text chat."""
import os,sys,json,hashlib,time,datetime,math,random,subprocess,threading,socket,struct,re,tempfile,fcntl,sqlite3,array,urllib.request,urllib.error
from pathlib import Path
from gi.repository import Gio,GLib
D=Path(GLib.get_user_data_dir())
S=Path(GLib.get_user_state_dir())/'hexane-jarvis'
APP=D/'hexane-jarvis/jarvis.py'
ENTRY=D/'applications/com.hexane.Jarvis.desktop'
HUB=D/'hexane-settings/settings.py'
ORBIT=D/'gnome-shell/extensions/orbit-power@hexane.local/extension.js'
BACK=S/'install.json'
ID='com.hexane.Jarvis'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):
    need(not p.is_symlink() and not p.parent.is_symlink(),'Linked path left alone')
    if not p.exists():return None
    need(p.is_file() and p.stat().st_uid==os.getuid() and p.stat().st_size<2000000,'Unexpected file '+str(p))
    return p.read_text()
def put(p,s):
    read(p)
    if s is None:p.unlink(missing_ok=True);return
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        t=Path(f.name)
        try:
            f.write(s.encode());f.flush();os.fsync(f.fileno())
            if p.exists():os.fchmod(f.fileno(),p.stat().st_mode & 0o777)
            f.close();os.replace(t,p)
        finally:t.unlink(missing_ok=True)
def sha(s):return hashlib.sha256(s.encode()).hexdigest() if s is not None else None
BASE='org.gnome.settings-daemon.plugins.media-keys'
SHORT='/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/hexane-jarvis/'
def shortcut(remove=False):
    import gi
    gi.require_version('Gtk','3.0')
    from gi.repository import Gtk
    src=Gio.SettingsSchemaSource.get_default()
    if not src or not all(src.lookup(n,True) for n in [BASE,BASE+'.custom-keybinding']):return False
    g=Gio.Settings.new(BASE);key='custom-keybindings';paths=list(g.get_strv(key))
    item=lambda path:Gio.Settings.new_with_path(BASE+'.custom-keybinding',path)
    slot=item(SHORT);cmd='/usr/bin/python3 -I '+GLib.shell_quote(str(APP))+' --open'
    if remove:
        if slot.get_string('command')==cmd:
            need(g.set_strv(key,[x for x in paths if x!=SHORT]),'Shortcut removal failed')
            for k in ('name','command','binding'):slot.reset(k)
            Gio.Settings.sync()
        return False
    if SHORT in paths or slot.get_string('command'):return False
    binds=[item(p).get_string('binding') for p in paths]
    for name in ['org.gnome.desktop.wm.keybindings','org.gnome.shell.keybindings','org.gnome.mutter.keybindings',BASE]:
        schema=src.lookup(name,True)
        if schema:
            settings=Gio.Settings.new(name)
            for k in schema.list_keys():
                if k!=key and settings.get_value(k).get_type_string()=='as':binds.extend(settings.get_strv(k))
    if any(x and Gtk.accelerator_parse(x)==Gtk.accelerator_parse('<Super>j') for x in binds):return False
    if not g.is_writable(key) or not all(slot.is_writable(k) for k in ('name','command','binding')):return False
    slot.set_string('name','HEXANE JARVIS');slot.set_string('binding','<Super>j');slot.set_string('command',cmd)
    ok=g.set_strv(key,paths+[SHORT]);Gio.Settings.sync();return ok
def install(mode):
    need(not re.search(r'["\\%`$\n\r]',str(APP)),'Unsupported directory name')
    if os.environ.get('DBUS_SESSION_BUS_ADDRESS'):
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        for name in (ID,'com.hexane.Settings'):
            need(not bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','NameHasOwner',GLib.Variant('(s)',(name,)),None,Gio.DBusCallFlags.NONE,2500,None).unpack()[0],'Close JARVIS and HEXANE Settings first.')
    names={'app':APP,'entry':ENTRY,'hub':HUB,'orbit':ORBIT}
    if BACK.exists():
        meta=json.loads(read(BACK));old={names[k]:v for k,v in meta['old'].items()}
        for k,h in meta['new'].items():need(sha(read(names[k]))==h,'Changed file left alone · '+k)
        allowed=['21c4457976d1e755d8dcbdd62b739039267239b260d9990ae142e121ea4c9190', '08bbf0618acc676e3b4a78cd2e5abec1f93d415b18a2c915ca1372744f189961']
        previous=read(APP);source=Path(__file__).read_text()
        before=read(BACK)
        if mode!='--undo' and previous==source:print('Already installed.');return
        if mode!='--undo' or 'preAPI' in meta:
            if mode=='--undo':
                need(previous==source and sha(meta['preAPI']) in allowed,'Cannot verify prior installation.')
                dest=meta.pop('preAPI')
            else:
                need(sha(previous) in allowed,'Unrecognized JARVIS build. Nothing changed.')
                if mode=='--check':print('Ready to update.');return
                meta['preAPI']=previous;dest=source
            meta['new']['app']=sha(dest)
            try:
                put(APP,dest);put(BACK,json.dumps(meta))
            except Exception:
                put(APP,previous);put(BACK,before);raise
            print('Previous JARVIS restored.' if mode=='--undo' else 'Gemini API build installed. Open JARVIS.')
            return
        need(previous==source,'No matching build.')
        if meta['shortcut']:shortcut(True)
        for p in reversed(old):put(p,old[p])
        put(BACK,None);print('Restored. Local notes kept.');return
    need(mode!='--undo','No installation to undo')
    need(read(APP) is None and read(ENTRY) is None,'Other JARVIS installation found')
    new={'app':Path(__file__).read_text(),'entry':f'[Desktop Entry]\nType=Application\nName=HEXANE JARVIS\nExec=/usr/bin/python3 -I "{APP}" --open\nIcon=audio-input-microphone\nCategories=Utility;\nTerminal=false\n'}
    if sha(read(HUB))=='0b6bf7f3328763031c410febcf99779d6343c11d42db94e880ffc564fef0c4dc':
        line="        heading(self.list,'Services')"
        new['hub']=read(HUB).replace(line,line+'''\n        add(self.list,btn('Open JARVIS',lambda:self.safe(lambda:subprocess.Popen(['/usr/bin/python3','-I',str(D/'hexane-jarvis/jarvis.py'),'--open'])),'flatx','audio-input-microphone-symbolic'))''',1)
        compile(new['hub'],str(HUB),'exec')
    if sha(read(ORBIT))=='23bb174b1b419baf9c0da9706a0cc7719280bfabaeac12d69d27242163714184':
        line="            button(top,'Media',"
        new['orbit']=read(ORBIT).replace(line,"""            button(top,'JARVIS',()=>{this._deskClose();const p=GLib.build_filenamev([GLib.get_user_data_dir(),'hexane-jarvis','jarvis.py']);if(GLib.file_test(p,GLib.FileTest.IS_REGULAR))Gio.Subprocess.new(['/usr/bin/python3','-I',p,'--open'],Gio.SubprocessFlags.NONE);});
"""+line,1)
    print('Components ready · '+', '.join(new))
    if mode=='--check':return
    old={k:read(names[k]) for k in new}
    meta=dict(old=old,new={k:sha(v) for k,v in new.items()},shortcut=False)
    written=[]
    try:
        put(BACK,json.dumps(meta))
        for k,s in new.items():
            need(read(names[k])==old[k],'File changed during installation')
            put(names[k],s);written.append(k)
        meta['shortcut']=shortcut()
        put(BACK,json.dumps(meta))
    except Exception:
        if meta['shortcut']:shortcut(True)
        for k in reversed(written):put(names[k],old[k])
        put(BACK,None);raise
    print('Search HEXANE JARVIS in Applications.'+(' Super + J registered.' if meta['shortcut'] else ' Shortcut unavailable or in use.'))
    if 'orbit' in new:print('Orbit button appears after your next login.')
BUS='com.hexane.Synapse1'
def syn(method,params):
    return Gio.bus_get_sync(Gio.BusType.SESSION,None).call_sync(BUS,'/com/hexane/Synapse1','org.freedesktop.DBus.Properties' if method=='GetAll' else BUS,method,params,None,Gio.DBusCallFlags.NO_AUTO_START,1200,None).unpack()
def connections():
    phone='Synapse unavailable'
    shield='Status unavailable'
    try:
        d=syn('GetAll',GLib.Variant('(s)',(BUS,)))[0]
        phone='Disconnected'
        if d['Connected']:
            phone='Connected'+('  ·  %s%%'%d['Battery'] if 0<=d['Battery']<=100 else '')+('  ·  Charging' if d['Charging'] else '')
    except Exception:pass
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(1)
            sock.connect('/run/study-shield/shield.sock')
            if struct.unpack('3i',sock.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]!=0:raise ValueError()
            sock.sendall(b'{"type":"GET_STATE"}\n')
            data=json.loads(sock.makefile('rb').readline(16384))
            if data['ok'] and type(data['state']['active']) is bool:shield='Study session active' if data['state']['active'] else 'Off'
    except Exception:pass
    return phone,shield
def hardware():
    mem={l.split(':')[0]:int(l.split()[1]) for l in Path('/proc/meminfo').read_text().splitlines()}
    out=['RAM    %.1f / %.1f GiB'%((mem['MemTotal']-mem['MemAvailable'])/1048576,mem['MemTotal']/1048576)]
    temps=[]
    for h in Path('/sys/class/hwmon').glob('hwmon*'):
        try:
            if (h/'name').read_text().strip() not in ('coretemp','k10temp','cpu_thermal'):continue
            for p in h.glob('temp*_input'):
                v=int(p.read_text())/1000
                if 0<v<140:temps.append(v)
        except (OSError,ValueError):pass
    out.append('CPU peak sensor    '+(f'{max(temps):.0f} °C' if temps else 'Unavailable'))
    for b in Path('/sys/class/power_supply').glob('BAT*'):
        try:out.append('Battery    '+(b/'capacity').read_text().strip()+'% · '+(b/'status').read_text().strip())
        except OSError:pass
    return '\n'.join(out)
def pressure():
    rows=[]
    for p in Path('/proc').glob('[0-9]*'):
        try:
            a=(p/'status').read_text(errors='replace')
            rows.append((int(re.search(r'VmRSS:\s+(\d+)',a)[1]),a.splitlines()[0].split(':',1)[1].strip()))
        except (OSError,IndexError,TypeError):pass
    return 'Largest processes by resident memory\n'+'\n'.join(f'{name}    {size/1024:.0f} MiB' for size,name in sorted(rows,reverse=True)[:5])
TOOLS={'hardware':hardware,'memory':pressure,'phone':lambda:connections()[0],'study':lambda:connections()[1]}
def mcp():
    ready=initialized=False
    for raw in sys.stdin:
        msg={};rid=None
        try:
            msg=json.loads(raw);need(isinstance(msg,dict) and msg.get('jsonrpc')=='2.0','Bad request')
            method=msg.get('method');p=msg.get('params',{});rid=msg.get('id')
            if 'id' not in msg:
                if method=='notifications/initialized' and initialized:ready=True
                continue
            if method=='initialize':
                initialized=True
                version=p.get('protocolVersion')
                result=dict(protocolVersion=version if version in ['2024-11-05','2025-03-26','2025-06-18','2025-11-25'] else '2025-06-18',serverInfo=dict(name='hexane-local',version='1.0'),capabilities={'tools':{}})
            elif method=='ping':result={}
            elif not ready:raise ValueError('Initialize first')
            elif method=='tools/list':
                result={'tools':[dict(name=k,description=d,inputSchema=dict(type='object',properties={},additionalProperties=False)) for k,d in zip(TOOLS,['RAM, CPU temperature and battery','Five highest RSS processes','Synapse connection and battery','Study Shield state'])]}
            elif method=='tools/call':
                need(p.get('name') in TOOLS and p.get('arguments',{})=={},'Unknown tool or unexpected arguments')
                result={'content':[dict(type='text',text=TOOLS[p['name']]())]}
            else:raise KeyError()
            out=dict(result=result)
        except Exception as e:out=dict(error=dict(code=-32601 if isinstance(e,KeyError) else -32602,message='Unsupported request'))
        print(json.dumps(dict(jsonrpc='2.0',id=rid,**out)),flush=True)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None
def part(role,body):
    return {'role':role,'parts':[{'text':body}]}
def cloud(text,key,model,history):
    need(re.fullmatch(r'[!-~]{9,512}',key),'Invalid API key format.')
    need(re.fullmatch(r'gemini-[a-zA-Z0-9._-]{1,100}',model),'Check the Gemini model ID.')
    payload={'contents':history[-8:]+[part('user',text)],'generationConfig':{'maxOutputTokens':2048}}
    url='https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent'
    req=urllib.request.Request(url,json.dumps(payload).encode(),{'x-goog-api-key':key,'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=45) as r:
            data=json.loads(r.read(2000000))
    except urllib.error.HTTPError as e:
        msg={400:'Check the key, model or request.',401:'Key rejected.',403:'Access denied for this project.',404:'Model unavailable. Check the model ID.',429:'Quota or rate limit reached.',503:'Service busy. Try again later.'}
        raise ValueError(f'Gemini HTTP {e.code} · '+msg.get(e.code,'Request failed.')) from None
    except Exception:raise ValueError('Cannot reach Gemini or read its reply. Check your network.') from None
    try:
        if data.get('promptFeedback',{}).get('blockReason'):return None
        item=data['candidates'][0]
        if item.get('finishReason') not in (None,'STOP','MAX_TOKENS'):return None
        reply=''.join(p.get('text','') for p in item['content']['parts'] if not p.get('thought')).strip()
        if not reply:return None
        return reply.replace(key,'[hidden]')+('\n[Reply truncated]' if item.get('finishReason')=='MAX_TOKENS' else '')
    except Exception:raise ValueError('No readable text in the Gemini response.') from None
def notes(text=None,clear=False):
    S.mkdir(mode=0o700,parents=True,exist_ok=True)
    with sqlite3.connect(S/'notes.db') as db:
        db.execute('CREATE TABLE IF NOT EXISTS notes (body TEXT)')
        if clear:db.execute('DELETE FROM notes');return 'Notes cleared.'
        if text:db.execute('INSERT INTO notes VALUES (?)',(text,));return 'Saved locally.'
        return '\n'.join('• '+r[0] for r in db.execute('SELECT body FROM notes ORDER BY rowid DESC LIMIT 10')) or 'No notes yet. Try “remember bring my calculator”.'
def route(text):
    q=text.lower().strip().rstrip('?.!')
    if q.startswith('open '):
        name=q[5:].strip()
        need(name in ['settings','sentinel','study shield','synapse','files'],'Try open Settings, Sentinel, Study Shield, Synapse or Files.')
        return 'open',name
    if q.startswith('remember '):return 'note',text[9:].strip()
    if q=='clear notes':return 'clear',''
    if q in ['notes','my notes','show notes']:return 'read','notes'
    if q in ('help','commands'):return 'read','help'
    if re.search(r'\b(phone|synapse|mobile)\b',q):return 'read','phone'
    if 'study' in q:return 'read','study'
    if any(x in q for x in ['eating','using ram','most ram','process','memory']):return 'read','memory'
    if any(x in q for x in ['temp','hot','system','hardware','ram','battery','cpu','pulse','status']):return 'read','hardware'
    return 'read','help'
HELP='Try “system status”, “what’s eating my RAM?”, “phone battery”, “study status”, “open Sentinel”, “remember …”, “notes” or “clear notes”.'
def launch(name):
    if name in ('settings','sentinel'):
        p=HUB if name=='settings' else D/'hexane-sentinel/sentinel.py'
        need(p.is_file(),'App not installed.')
        subprocess.Popen(['/usr/bin/python3','-I',str(p)]+(['--open'] if name=='sentinel' else []))
    elif name=='synapse':syn('Activate',GLib.Variant('(s)',('show',)))
    elif name=='files':Gio.AppInfo.launch_default_for_uri(Path.home().as_uri(),None)
    elif name=='study shield':
        app=Gio.DesktopAppInfo.new('study-shield.desktop')
        need(app and app.launch([],None),'Use the Study Shield tile in Quick Settings.')
    else:raise ValueError('Unavailable')
    return 'Launch requested.'
CSS=b"""
window,dialog {background:#121318;color:#F0F2F5;}
label {color:#F0F2F5;}
.brand {letter-spacing:3px;font-weight:bold;font-size:11pt;}
.small {font-size:10pt;color:#9CA3AF;}
.hero {font-size:19pt;font-weight:600;}
button,entry {background-image:none;background-color:#252832;color:#F0F2F5;box-shadow:none;text-shadow:none;border-radius:14px;border:1px solid #343844;padding:9px 13px;}
button:hover {background-color:#404655;}
button.primary {background:#C4CFE5;} button.primary label {color:#151923;font-weight:bold;}
button:disabled {opacity:.55;}
entry:focus {border-color:#C4CFE5;}
.panel {background:#1B1E26;border:1px solid #343844;border-radius:14px;padding:16px;}
.state {color:#a9ebd3;font-weight:bold;font-size:10pt;}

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
"""
def box(v=False,s=10):return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if v else Gtk.Orientation.HORIZONTAL,spacing=s)
def add(p,w,k='',grow=False):
    p.pack_start(w,grow,grow,0)
    if k:w.get_style_context().add_class(k)
    return w
def label(p,t,k='',grow=False):
    w=add(p,Gtk.Label(label=t,xalign=0),k,grow);w.set_line_wrap(True);w.set_max_width_chars(58);w.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR);return w
def btn(p,t,fn,k=''):
    w=add(p,Gtk.Button(label=t),k);w.connect('clicked',lambda *_:fn());return w
if "--mcp" not in sys.argv:
    import gi
    gi.require_version("Gtk","3.0");gi.require_version("Gdk","3.0")
    from gi.repository import Gtk,Gdk,Pango,GdkPixbuf
    import io,cairo
class Jarvis(Gio.Application if "--mcp" in sys.argv else Gtk.Application):
    def __init__(self):
        super().__init__(application_id=ID)
        self.w=None;self.rec=None;self.level=0;self.busy=False;self.online=False;self.key='';self.model='gemini-3.1-flash-lite';self.demo=False;self.history=[];self.frame=0
    def do_activate(self):
        if self.w:self.w.present();self.entry.grab_focus();return
        css=Gtk.CssProvider();css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,600)
        w=self.w=Gtk.ApplicationWindow(application=self,title='HEXANE   /   JARVIS')
        moon_bar = Gtk.HeaderBar(title=w.get_title(), show_close_button=True)
        moon_bar.get_style_context().add_class('moon')
        moon_bar.set_decoration_layout(':minimize,maximize,close')
        w.set_titlebar(moon_bar)
        moon_bar.show()
        w.set_default_size(654,485);w.set_position(Gtk.WindowPosition.CENTER);w.connect('destroy',self.close)
        w.connect('key-press-event',self.kbd)
        base=box(True,14);base.set_border_width(22);w.add(base)
        h=add(base,box());label(h,'HEXANE   /   JARVIS','brand',True)
        self.reset=btn(h,'New chat',self.fresh);self.reset.set_no_show_all(True)
        self.mode=btn(h,'Gemini API',self.configure)
        main=add(base,box(True,9),'panel',True)
        self.state=label(main,'●   LOCAL    /    READY','state')
        self.wave=add(main,Gtk.Image());self.paint()
        self.title=label(main,'What do you need?','hero')
        sc=add(main,Gtk.ScrolledWindow(),'',True);sc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC);sc.set_min_content_height(84)
        holder=box(True);sc.add(holder);self.sc=sc
        self.reply=label(holder,'Check your laptop, find what’s using RAM or ask about your phone. Local commands stay on this device.','small');self.reply.set_selectable(True)
        self.shortcuts=add(base,box(False,6));self.shortcuts.set_homogeneous(True)
        for t,q in [('System','system'),('Top RAM','processes'),('Phone','phone'),('Study','study'),('Notes','notes')]:
            btn(self.shortcuts,t,lambda x=q:self.send(x))
        h=add(base,box(False,7));self.mic=btn(h,'Mic test',self.microphone)
        self.entry=add(h,Gtk.Entry(),'',True);self.entry.set_max_length(2500);self.entry.set_placeholder_text('Type a local command or “help”')
        self.entry.connect('activate',lambda *_:self.send())
        self.submit=btn(h,'Run  ↵',self.send,'primary')
        self.hint=label(base,'Enter to run    ·    Esc to close    ·    Mic test stays local','small')
        w.show_all();self.entry.grab_focus()
    def kbd(self,w,e):
        if e.keyval==Gdk.KEY_Escape:w.destroy();return True
        return False
    def close(self,*_):
        self.stop();self.key='';self.history=[];self.w=None;self.quit()
    def paint(self):
        width,height=530,82
        sf=cairo.ImageSurface(cairo.FORMAT_ARGB32,width,height);c=cairo.Context(sf)
        c.translate(width/2,height/2)
        for i in range(-32,33):
            f=i/32;phase=self.frame*.22
            amp=.13+self.level*1.9 if self.rec else .57 if self.busy else .4
            a=2+amp*54*(1-abs(f))**1.4*(.45+.55*math.sin(i*.36+phase)**2)
            c.set_source_rgba(.65+.24*abs(f),.79,.99,.97-.65*abs(f));c.set_line_width(3.2);c.set_line_cap(1)
            c.move_to(i*width/72,-a);c.line_to(i*width/72,a);c.stroke()
        buf=io.BytesIO();sf.write_to_png(buf)
        loader=GdkPixbuf.PixbufLoader.new_with_type('png')
        loader.write(buf.getvalue());loader.close()
        self.wave.set_from_pixbuf(loader.get_pixbuf())
    def animate(self):
        if not self.w:return False
        self.frame+=1;self.paint()
        return bool(self.busy or self.rec)
    def show(self,t,body):
        self.title.set_text(t[:52]);self.reply.set_text(body[:8000]);self.sc.get_vadjustment().set_value(0)
    def confirm(self,t):
        d=Gtk.MessageDialog(transient_for=self.w,modal=True,buttons=Gtk.ButtonsType.OK_CANCEL,text=t)
        ok=d.run()==Gtk.ResponseType.OK;d.destroy();return ok
    def fresh(self):
        if self.busy:return
        self.history=[];self.entry.set_text('')
        self.show('New chat','Session context cleared.')
    def configure(self):
        if self.busy:return
        self.stop()
        if self.online:
            self.key='';self.setmode(False);return
        d=Gtk.Dialog(title='Gemini API',transient_for=self.w,modal=True)
        d.add_button('Cancel',Gtk.ResponseType.CANCEL);d.add_button('Offline demo',42);yes=d.add_button('Enable for this session',Gtk.ResponseType.OK);yes.set_sensitive(False)
        p=d.get_content_area();p.set_border_width(18);p.set_spacing(12)
        label(p,'Gemini API','hero')
        label(p,'Live mode sends your question and up to four previous exchanges directly to Google. API charges may apply. No local tools, notes or microphone data are attached. Offline demo sends nothing.','small')
        label(p,'Model ID');model=add(p,Gtk.Entry());model.set_text(self.model)
        label(p,'API key   ·   held in memory until disconnect or exit')
        key=add(p,Gtk.Entry());key.set_visibility(False);key.set_input_purpose(Gtk.InputPurpose.PASSWORD)
        ok=add(p,Gtk.CheckButton(label='I’m 18 or older and this use complies with Google’s API terms.'))
        update=lambda *_:yes.set_sensitive(ok.get_active() and len(key.get_text().strip())>8 and bool(model.get_text().strip()))
        for w in (model,key):w.connect('changed',update)
        ok.connect('toggled',update);d.show_all()
        answer=d.run()
        self.demo=answer==42
        if self.demo:self.key='';self.setmode(True)
        elif answer==Gtk.ResponseType.OK and yes.get_sensitive():
            self.key=key.get_text().strip();self.model=model.get_text().strip();self.setmode(True)
        key.set_text('');d.destroy()
    def setmode(self,on):
        self.history=[]
        if not on:self.key='';self.demo=False
        self.online=on;self.reset.set_visible(on);self.entry.set_text('');self.mode.set_label('Disconnect' if on else 'Gemini API')
        self.state.set_text('●   OFFLINE DEMO' if self.demo else '●   GEMINI    /    TEXT' if on else '●   LOCAL    /    READY')
        self.shortcuts.set_visible(not on);self.mic.set_visible(not on);self.submit.set_label('Send' if on else 'Run  ↵')
        self.entry.set_placeholder_text('Try a test message' if self.demo else 'Ask Gemini' if on else 'Type a local command or “help”')
        self.show('Offline demo' if self.demo else 'Gemini API' if on else 'Local commands','Simulated replies only. Nothing is sent.' if self.demo else 'Send a message to test your connection. Desktop actions are disabled.' if on else HELP)
        self.hint.set_text('Context    ·    Last four exchanges    ·    Disconnect clears the session' if on else 'Enter runs locally    ·    Esc closes')
    def stop(self):
        p=self.rec;self.rec=None;self.level=0
        if p:
            if p.poll() is None:p.terminate()
            self.mic.set_label('Mic test');self.state.set_text('●   LOCAL    /    READY');self.paint()
            self.show('Microphone off','Audio discarded. No sound was saved or uploaded.')
    def microphone(self):
        if self.rec:self.stop();return
        if self.busy:return
        try:p=subprocess.Popen(['/usr/bin/parec','--raw','--format=s16le','--channels=1','--rate=16000','--latency-msec=60'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        except OSError:self.show('Mic unavailable','Install pulseaudio-utils for the local test.');return
        self.rec=p;self.mic.set_label('Stop');self.state.set_text('●   LOCAL    /    MIC ON')
        self.show('Say something','Checking the input level for 10 seconds. Speech recognition is not connected yet.')
        GLib.timeout_add(45,self.animate)
        def finish():
            if self.rec is p:
                self.stop()
                if p.poll() is not None:self.show('Mic unavailable','Check microphone permissions and audio settings.')
            return False
        def capture():
            try:
                while self.rec is p:
                    b=p.stdout.read(1600)
                    if not b:break
                    a=array.array('h',b)
                    if self.rec is p:self.level=min(.36,math.sqrt(sum(v*v for v in a)/len(a))/6000)
            finally:
                if p.poll() is None:p.terminate()
                p.wait();p.stdout.close();GLib.idle_add(finish)
        threading.Thread(target=capture,daemon=True).start()
        GLib.timeout_add_seconds(10,lambda:(self.stop() if self.rec is p else None) or False)
    def send(self,text=None):
        if self.busy:return
        self.stop();q=(text or self.entry.get_text()).strip()
        if not q:return
        if re.search(r'\b(?:sk-[\w-]{8,}|AIza[\w-]{20,}|AQ\.[\w-]{20,})',q) or (self.key and self.key in q):self.entry.set_text('');self.show('Key detected','Keep keys out of messages.');return
        if self.online:
            if text:return
            kind,target='cloud','Demo reply' if self.demo else 'Gemini'
        else:
            try:kind,target=route(q)
            except ValueError as e:self.show('Local commands',str(e));return
            if kind=='open' and not self.confirm('Open '+target+'?'):return
            if kind=='clear' and not self.confirm('Delete all local JARVIS notes?'):return
        self.entry.set_text('');self.busy=True;self.show('One moment…','');GLib.timeout_add(45,self.animate)
        for w in [self.shortcuts,self.submit,self.mode,self.mic,self.reset]:w.set_sensitive(False)
        def done(title,body):
            if not self.w:return False
            self.busy=False;self.show(title,body)
            for w in [self.shortcuts,self.submit,self.mode,self.mic,self.reset]:w.set_sensitive(True)
            return False
        def work():
            try:
                if kind=='cloud':
                    result=('Simulated response · Message received locally. No API call was made.' if self.demo else cloud(q,self.key,self.model,self.history))
                    need(result,'Gemini returned no displayable reply.')
                    if self.w:self.history=(self.history+[part('user',q),part('model',result)])[-8:]
                elif kind=='open':result=launch(target)
                elif kind=='clear':result=notes(clear=True)
                elif kind=='note':result=notes(target)
                elif target=='notes':result=notes()
                elif target=='help':result=HELP
                else:result=TOOLS[target]()
                title='Local notes' if kind in ('note','clear') else target.capitalize()
            except Exception as e:title='Couldn’t complete that';result=str(e)[:220] if kind!='cloud' or isinstance(e,ValueError) else 'Cloud request failed.'
            GLib.idle_add(done,title,result)
        threading.Thread(target=work,daemon=True).start()
def gui():
    return Jarvis().run([sys.argv[0]])
if __name__=='__main__':
    os.umask(0o077)
    try:
        need(os.getuid()!=0,'Run without sudo.')
        mode=sys.argv[1:] or ['--install']
        need(len(mode)==1 and mode[0] in ('--install','--open','--check','--undo','--mcp'),'Invalid option')
        if mode[0]=='--open':sys.exit(gui())
        elif mode[0]=='--mcp':mcp()
        else:
            S.mkdir(parents=True,exist_ok=True,mode=0o700)
            with open(S/'install.lock','a') as fd:
                fcntl.flock(fd,fcntl.LOCK_EX);install(mode[0])
    except Exception as e:sys.exit('JARVIS · '+str(e))
