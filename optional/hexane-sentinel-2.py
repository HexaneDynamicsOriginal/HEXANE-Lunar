#!/usr/bin/python3
"""HEXANE Sentinel 2.0 | Local network monitor and explicit policy controls."""
import os,sys,re,time,json,tempfile,stat,threading,subprocess,ipaddress,hashlib,fcntl
from pathlib import Path
from collections import OrderedDict,defaultdict,deque
import gi
gi.require_version('Gtk','3.0')
from gi.repository import GLib,Gtk,Gdk,Gio
HOME=Path.home()
DATA=Path(GLib.get_user_data_dir())
BASE=DATA/'hexane-sentinel'
APP=BASE/'sentinel.py'
DESK=DATA/'applications/hexane-sentinel.desktop'
STATE=Path(GLib.get_user_state_dir())/'hexane-sentinel'
AUTO=Path(GLib.get_user_config_dir())/'autostart/hexane-sentinel.desktop'
HISTORY=STATE/'history.json'
RULES=STATE/'rules.json'
FLAT=DATA/'flatpak/overrides'
UFW='/usr/sbin/ufw'
NFT='/usr/sbin/nft'
PK='/usr/bin/pkexec'
FP='/usr/bin/flatpak'
TITLE='HEXANE Sentinel'
def need(test,msg):
    if not test:raise ValueError(msg)
def read(p):
    need(not p.is_symlink(),'Linked file left alone')
    if not p.exists():return None
    s=p.stat()
    need(stat.S_ISREG(s.st_mode) and s.st_uid==os.getuid() and s.st_size<4000000,'Unexpected file '+str(p))
    return p.read_bytes()
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    need(not p.parent.is_symlink(),'Linked folder left alone')
    read(p)
    if b is None:p.unlink(missing_ok=True);return
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(b);f.flush();os.fsync(f.fileno());f.close();os.replace(tmp,p)
        finally:tmp.unlink(missing_ok=True)
def load(p,default):return json.loads(read(p) or json.dumps(default))
def save(p,v):put(p,json.dumps(v).encode())
def launcher(bg=False):
    need(not re.search(r'["`$%\\\n\r]',str(APP)),'Unsupported path')
    return ('[Desktop Entry]\nType=Application\nName=HEXANE Sentinel\nComment=Network monitor and firewall controls\nExec=/usr/bin/python3 -I "'+str(APP)+'" '+('--background' if bg else '--open')+'\nIcon=security-high\nTerminal=false\nCategories=System;Security;\n').encode()
def install(undo):
    old=read(APP);desk=read(DESK);new=Path(__file__).read_bytes()
    backup=STATE/'previous.json'
    if not undo and old==new and desk==launcher():print('Already installed.');return
    if undo:
        need(old==new and desk==launcher() and backup.exists(),'No matching installation to undo.')
        need(not load(RULES,[]) and not list(STATE.glob('block-*.json')) and not (STATE/'pause').exists(),'Restore managed rules, app permissions and any pause first.')
        need(read(AUTO) is None,'Turn off Start at login first.')
        pair=[bytes.fromhex(b) if b is not None else None for b in load(backup,[])]
        need(len(pair)==2,'Invalid backup')
    else:
        need(not backup.exists(),'Previous installation found. Refusing to overwrite.')
        if old is not None or desk is not None:
            need(old and hashlib.sha256(old.rstrip(b'\n')).hexdigest()=='2d186e12bf96fdeace4afceaa87fcfc25b464fcdcc7e73bf54894d2581df8bdb' and desk==('[Desktop Entry]\nType=Application\nName=HEXANE Sentinel\nComment=Network security dashboard\nExec=/usr/bin/python3 -I "'+str(APP)+'" --open\nIcon=security-high\nTerminal=false\nCategories=System;Security;\n').encode(),'Unrecognised installation. Left alone.')
        pair=[new,launcher()]
        save(backup,[b.hex() if b is not None else None for b in (old,desk)])
    try:put(APP,pair[0]);put(DESK,pair[1])
    except Exception:
        put(APP,old);put(DESK,desk)
        if not undo:put(backup,None)
        raise
    if undo:put(backup,None)
    print('Previous installation restored. History kept.' if undo else 'Installed. Open HEXANE Sentinel from Applications. No network settings changed.')
def run(argv,timeout=8):
    p=subprocess.run(argv,capture_output=True,text=True,errors='replace',timeout=timeout,env=dict(os.environ,LC_ALL='C'))
    if argv[0]=='/usr/bin/ss' and p.stderr.strip() and not p.stdout.strip():raise RuntimeError(p.stderr[:140])
    if p.returncode:raise RuntimeError((p.stderr or p.stdout or 'Request cancelled or failed').strip()[:450])
    return p.stdout.strip()
def admin(tool,*args):
    need(tool in (UFW,NFT) and os.access(tool,os.X_OK),'Missing '+tool)
    return run([PK,tool,*args],120)
def fmt(n):
    for u in ('B','KiB','MiB','GiB','TiB'):
        if n<1024 or u=='TiB':return f'{n:.1f} {u}'
        n/=1024
def counters():
    result={}
    for p in Path('/sys/class/net').glob('*'):
        if p.name=='lo':continue
        try:result[p.name]=tuple(int((p/'statistics'/k).read_text()) for k in ('rx_bytes','tx_bytes'))
        except (OSError,ValueError):pass
    return result
def parse(raw):
    for line in raw.splitlines():
        fields=line.split(None,6)
        if len(fields)<6 or fields[0] not in ('tcp','udp'):continue
        proto,state,_,_,local,peer=fields[:6]
        info=fields[6] if len(fields)>6 else ''
        owner=re.search(r'\("([^"]+)",pid=(\d+)',info)
        name,pid=owner.groups() if owner else ('Unknown','—')
        values=dict(re.findall(r'\b(ino|sk|bytes_received|bytes_acked):(\w+)',info))
        key=(proto,local,peer,pid,values.get('sk',values.get('ino','')))
        amount=tuple(int(values.get(k,0)) for k in ('bytes_received','bytes_acked')) if any(x in values for x in ('bytes_received','bytes_acked')) else None
        yield (name,pid,proto,state,local,peer),key,amount
def classification(row):
    name,pid,pr,state,local,peer=row
    addr,_,port=local.rpartition(':')
    if state=='LISTEN' and addr in ('*','0.0.0.0','[::]','::'):return 'Wildcard listener',local
    if state not in ('ESTAB','SYN-SENT','SYN-RECV'):return None
    try:ip=ipaddress.ip_address(peer.rpartition(':')[0].strip('[]').split('%')[0])
    except ValueError:return None
    if ip.is_loopback:return None
    return ('Public peer' if ip.is_global else 'Local peer'),peer
class Monitor:
    def __init__(self):
        self.prev={};self.net={};self.t=None;self.seen=OrderedDict();self.apps=defaultdict(lambda:[0,0]);self.first=True
        self.history=deque(load(HISTORY,[])[:500],maxlen=500);self.alerts={}
    def sample(self,raw,net,now):
        elapsed=max(.001,now-(self.t or now));self.t=now
        rates=defaultdict(lambda:[0,0]);fresh={};rows=[];notices=[];changed=False
        for row,key,amount in parse(raw):
            rows.append(row);name=row[0]
            if amount is not None and name!='Unknown':
                fresh[key]=amount
                for i in (0,1):
                    d=max(0,amount[i]-self.prev.get(key,amount)[i])
                    rates[name][i]+=d/elapsed;self.apps[name][i]+=d
            event=classification(row)
            if not event:continue
            kind,endpoint=event;identity=(name,kind,endpoint,row[2])
            if identity not in self.seen and len(self.seen)>=20000 and next(iter(self.seen.values()))<now-60:self.seen.popitem(last=False)
            if identity not in self.seen and len(self.seen)<20000:
                when=time.strftime('%d %b %H:%M:%S')
                self.history.appendleft([when,name,kind,endpoint,row[2]]);changed=True
                if not self.first and kind!='Local peer':
                    k=(name,kind)
                    if now-self.alerts.get(k,-999)>300:
                        self.alerts[k]=now;notices.append(name+' · '+kind+' · '+endpoint)
            if identity in self.seen or len(self.seen)<20000:
                self.seen[identity]=now;self.seen.move_to_end(identity)
        while self.seen and now-next(iter(self.seen.values()))>3600:self.seen.popitem(last=False)
        self.alerts={k:t for k,t in self.alerts.items() if now-t<301}
        self.first=False;self.prev=fresh
        if changed:save(HISTORY,list(self.history))
        interfaces=[];totals=[0,0]
        for n,vals in sorted(net.items()):
            speed=[max(0,v-self.net.get(n,vals)[i])/elapsed for i,v in enumerate(vals)]
            totals=[x+y for x,y in zip(totals,speed)]
            interfaces.append([n,*map(fmt,vals),*[fmt(x)+'/s' for x in speed]])
        self.net=net
        apps=[[n,*map(fmt,self.apps[n]),*[fmt(x)+'/s' for x in rates[n]]] for n in sorted(self.apps,key=lambda n:-sum(self.apps[n]))]
        return rows,apps,interfaces,totals,notices
def policy(verb,port,proto,source):
    need(verb in ('allow','deny') and proto in ('tcp','udp'),'Invalid rule')
    need(re.fullmatch('[0-9]{1,5}',port) and 0<int(port)<=65535,'Enter a port from 1 to 65535')
    net=ipaddress.IPv4Network(source,strict=True)
    need(net.prefixlen>=8,'Choose a specific IPv4 source or subnet, /8 or narrower')
    need(verb=='deny' or any(net.subnet_of(ipaddress.ip_network(n)) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')),'Allow rules require a private LAN source')
    src=str(net.network_address) if net.prefixlen==32 else str(net)
    return [verb,'in','on','wlo1','from',src,'to','any','port',str(int(port)),'proto',proto]
def tag(rule):return 'HexaneSentinel-'+hashlib.sha256(' '.join(rule).encode()).hexdigest()[:12]
def ruleset(rule,remove=False):
    need(len(rule)==12 and policy(rule[0],rule[9],rule[11],rule[5])==rule,'Unexpected rule')
    status=admin(UFW,'status','verbose')
    need('Status: active' in status,'UFW must already be active. No change.')
    known=load(RULES,[]);mark=tag(rule)
    port=rule[9]
    matches=[l for l in status.splitlines() if re.search(r'(?<!\d)'+port+r'(?!\d)',l)]
    own=[l for l in matches if l.strip().endswith('# '+mark) and 'on wlo1' in l and rule[5] in l and rule[0].upper() in l and port+'/'+rule[11] in l]
    if remove and rule in known and not matches and mark not in status:
        known.remove(rule);save(RULES,known)
        return 'Rule absent from UFW. Cleared local record.'
    if remove:
        need(rule in known and len(own)==1,'Cannot verify this exact managed rule. Nothing deleted.')
        msg=admin(UFW,'delete',*rule)
        known.remove(rule);save(RULES,known)
    else:
        if own:
            if rule not in known:save(RULES,known+[rule])
            return 'Rule already present.'
        need(not matches and mark not in status,'This port already appears in UFW. Existing rules left alone. Inspect UFW for details.')
        if rule not in known:save(RULES,known+[rule])
        try:msg=admin(UFW,*rule,'comment',mark)
        except Exception:
            if rule not in known:save(RULES,known)
            raise
    return msg+'\nCheck rule order under Inspect UFW. Earlier matching rules take priority.'
def menus():
    if not os.access(FP,os.X_OK):return []
    return sorted(set(x for x in run([FP,'list','--app','--columns=application']).splitlines() if re.fullmatch(r'[a-zA-Z][\w.-]+',x)))
def appblock(name,restore):
    need(re.fullmatch(r'[A-Za-z][\w.-]+',name) and '.' in name,'Select a Flatpak app')
    path=FLAT/name;bak=STATE/('block-'+name+'.json')
    need(not FLAT.is_symlink(),'Linked overrides directory')
    before=read(path)
    if restore:
        saved=load(bak,{})
        need(before is not None and saved.get('after')==before.hex(),'App permissions changed elsewhere. Left alone.')
        put(path,None if saved['before'] is None else bytes.fromhex(saved['before']))
        put(bak,None)
    else:
        need(name in menus() and read(bak) is None,'Already managed or missing app')
        run([FP,'override','--user','--unshare=network',name])
        after=read(path)
        if after==before:return 'Override unchanged. No backup needed.'
        try:
            need(after and b'!network' in after,'Could not verify network override')
            save(bak,dict(before=before.hex() if before is not None else None,after=after.hex()))
        except Exception:put(path,before);raise
    return 'Permission updated. Fully quit and reopen '+name+'.'
def isolated(path):
    need(path.is_file() and os.access(path,os.X_OK),'Choose an executable')
    cmd=['/usr/bin/unshare','--user','--map-current-user','--net','--']
    run(cmd+['/usr/bin/true'])
    p=subprocess.Popen(cmd+[str(path)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    try:
        code=p.wait(1)
        return 'Launcher exited with code '+str(code)+'. No isolation confirmed.'
    except subprocess.TimeoutExpired:return 'Started in a separate network namespace. Existing processes and desktop services remain online.'
TABLE='hexane_sentinel_pause_v2'
def batch(name=TABLE):
    lines=['create table inet '+name,'add set inet '+name+' hold { typeof meta nfproto; flags timeout; timeout 5m; elements = { ipv4, ipv6 }; }']
    for hook in ('input','output','forward'):
        target='inet '+name+' '+hook
        lines+=['add chain '+target+' { type filter hook '+hook+' priority -150; policy accept; }']
        test={'input':'iifname != "lo" ','output':'oifname != "lo" ','forward':''}[hook]
        lines+=['add rule '+target+' '+test+'meta nfproto @hold counter drop']
    return '; '.join(lines)
def pause(restore):
    marker=STATE/'pause'
    if restore:
        need(marker.exists(),'No Sentinel pause recorded')
        try:admin(NFT,'delete','table','inet',TABLE)
        except RuntimeError as e:
            if 'No such file or directory' not in str(e):raise
        put(marker,None)
        return 'Sentinel pause removed.'
    need(not marker.exists(),'Use Restore to clean up the previous pause first.')
    need(os.access(NFT,os.X_OK),'Install nftables to use network pause.')
    admin(NFT,batch())
    put(marker,str(int(time.time()+300)).encode())
    return 'Paused for up to five minutes. Use Restore to remove the temporary table.'
CSS=b"""
window,dialog {background:#121318;color:#F0F2F5;}
label {color:#F0F2F5;} .muted {color:#9CA3AF;font-size:10pt;}
.title {font-size:19pt;font-weight:700;} .brand {letter-spacing:3px;font-weight:bold;}
.rail {background:#1B1E26;border-right:1px solid #343844;padding:18px;}
.card, scrolledwindow {background:#1B1E26;border-radius:14px;border:1px solid #343844;}
.card {padding:14px;} .num {font-size:16pt;font-weight:600;}
button,entry {background-image:none;background-color:#252832;color:#F0F2F5;box-shadow:none;text-shadow:none;border-radius:9px;border:1px solid #343844;padding:8px;}
button:hover {background:#404655;} button.nav {border:0;background:transparent;padding:12px;}
button.nav:hover {background:#242730;} button.active {background:#C4CFE5;}
button.active label {color:#121318;font-weight:bold;} button.warn {background:#512c36;}
treeview, textview text,viewport {background:#1B1E26;color:#F0F2F5;}
treeview:selected {background:#343844;} treeview header button {border-radius:0;border:0;background:#242731;}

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
def style(w,k):
    w.get_style_context().add_class(k);return w
def box(vertical=False,gap=9):return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=gap)
def add(parent,w,grow=False):parent.pack_start(w,grow,grow,0);return w
def label(p,t,k='',grow=False):
    l=Gtk.Label(label=t,xalign=0);l.set_line_wrap(True);l.set_max_width_chars(80)
    return add(p,style(l,k),grow)
def button(p,t,fn,k='',icon=None):
    b=style(Gtk.Button(),k);row=box();b.add(row)
    if icon:add(row,Gtk.Image.new_from_icon_name(icon,Gtk.IconSize.MENU))
    label(row,t,'',True);b.connect('clicked',lambda *_:fn());return add(p,b)
def table(p,cols):
    model=Gtk.ListStore(*[str]*len(cols));view=Gtk.TreeView(model=model)
    for i,col in enumerate(cols):
        cell=Gtk.CellRendererText();cell.set_property('ypad',8)
        c=Gtk.TreeViewColumn(col,cell,text=i);c.set_resizable(True);c.set_expand(True);view.append_column(c)
    sc=add(p,Gtk.ScrolledWindow(),True);sc.add(view);return model
def combo(p,items):
    w=add(p,Gtk.ComboBoxText())
    for i in items:w.append_text(i)
    w.set_active(0);return w
class Sentinel(Gtk.Application):
    def __init__(self,bg):
        super().__init__(application_id='com.hexane.Sentinel')
        self.bg=bg;self.w=None;self.busy=False;self.polling=False;self.rows=[];self.last_alert=-999
    def do_activate(self):
        if self.w:self.w.present();self.poll();return
        self.monitor=Monitor();self.cfg=load(STATE/'options.json',{})
        css=Gtk.CssProvider();css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),css,600)
        w=self.w=Gtk.ApplicationWindow(application=self,title=TITLE)
        moon_bar = Gtk.HeaderBar(title=w.get_title(), show_close_button=True)
        moon_bar.get_style_context().add_class('moon')
        moon_bar.set_decoration_layout(':minimize,maximize,close')
        w.set_titlebar(moon_bar)
        moon_bar.show()
        w.set_default_size(1070,690);w.set_icon_name('security-high')
        w.connect('delete-event',self.close)
        root=box(False,0);w.add(root)
        rail=style(add(root,box(True,6)),'rail');rail.set_size_request(190,-1)
        label(rail,'⬡   HEXANE','brand');label(rail,'Sentinel    /    2.0','muted')
        add(rail,Gtk.Separator(),False)
        body=add(root,box(True,13),True);body.set_border_width(23)
        self.title=label(body,'Connections','title')
        metrics=add(body,box());metrics.set_homogeneous(True);self.nums=[]
        for t in ['Download','Upload','Visible sockets']:
            card=style(add(metrics,box(True,3),True),'card');label(card,t,'muted');self.nums.append(label(card,'—','num'))
        self.stack=add(body,Gtk.Stack(),True);self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.nav={}
        def page(t,icon):
            self.nav[t]=button(rail,t,lambda:self.go(t),'nav',icon)
            b=box(True,10);self.stack.add_named(b,t);return b
        p=page('Connections','network-wired-symbolic')
        self.search=add(p,Gtk.SearchEntry());self.search.set_placeholder_text('Filter by app, port, address or state')
        self.search.connect('search-changed',lambda *_:self.filter())
        self.live=table(p,['Process','PID','Type','State','Local','Peer'])
        label(p,'TCP and UDP snapshots every 3 seconds. Some owners are hidden by Linux.','muted')
        p=page('Bandwidth','utilities-system-monitor-symbolic')
        self.usage=table(p,['Process','Received','Acknowledged','Down','Up'])
        label(p,'Estimated TCP changes since launch, grouped by process name. Short connections, UDP, missing owners and bytes between samples may be missed.','muted')
        self.interfaces=table(p,['Interface','Total in','Total out','Down','Up'])
        label(p,'Top speeds sum non-loopback interfaces. VPN traffic may count twice.','muted')
        p=page('Activity','document-open-recent-symbolic')
        label(p,'Last 500 observations on this device. New wildcard listeners and public peers deserve a look. Neither proves malicious activity.','muted')
        self.events=table(p,['Observed','Process','Event','Endpoint','Type'])
        button(p,'Clear local history',lambda:self.perform('Erase saved observations?',self.clear,True))
        p=page('App access','application-x-executable-symbolic')
        card=style(add(p,box(True)),'card');label(card,'Flatpak permissions','num')
        label(card,'Blocks direct network access for this user after a full app restart. Restore puts back the previous override if unchanged.','muted')
        self.choose=combo(card,[])
        line=add(card,box());button(line,'Block network',lambda:self.flat(False));button(line,'Restore access',lambda:self.flat(True))
        button(line,'Refresh apps',self.listapps)
        self.fpstatus=label(card,'','muted')
        card=style(add(p,box(True)),'card');label(card,'Offline launch','num')
        label(card,'Choose a trusted native executable to start in a separate network namespace. Quit existing copies first. This cannot block indirect access via desktop services. If namespaces are restricted, launch fails.','muted')
        button(card,'Choose executable…',self.pick)
        p=page('Firewall','security-high-symbolic')
        label(p,'UFW   /   Incoming IPv4 on wlo1 only. Review the existing order before applying. Administrator approval may be requested more than once.','muted')
        line=add(p,box());button(line,'Inspect UFW',lambda:self.perform(None,lambda:admin(UFW,'status','verbose')))
        button(line,'Synapse LAN',lambda:self.rule(False,True))
        line=add(p,box());self.verb=combo(line,['deny','allow']);self.proto=combo(line,['tcp','udp'])
        self.port=add(line,Gtk.Entry());self.port.set_width_chars(6);self.port.set_placeholder_text('Port')
        self.source=add(line,Gtk.Entry(),True);self.source.set_text('192.168.1.0/24')
        button(line,'Review rule',lambda:self.rule(False))
        line=add(p,box());self.managed=combo(line,[]);button(line,'Remove selected',lambda:self.rule(True))
        sc=add(p,Gtk.ScrolledWindow(),True);self.out=Gtk.TextView(editable=False,monospace=True);sc.add(self.out)
        self.out.get_buffer().set_text('Use Inspect UFW to read the current policy.\nOnly verified Sentinel rules can be removed here.')
        self.sync()
        p=page('Network pause','network-offline-symbolic')
        card=style(add(p,box(True,12)),'card');label(card,'Emergency pause','num')
        label(card,'Temporarily drops incoming, outgoing and forwarded IPv4 and IPv6 traffic in the host network namespace, except loopback. Includes unmanaged interfaces. Disconnects Synapse, remote desktop and other users.','muted')
        label(card,'Requires nftables. The drop conditions expire after five minutes even if Sentinel closes. Restore removes the dedicated table. Other namespaces, non-IP traffic and direct layer 2 access are outside its scope.','muted')
        r=add(card,box());button(r,'Pause for 5 minutes',lambda:self.perform('Disconnect this laptop for up to five minutes? Only do this locally.',lambda:pause(False)),'warn')
        button(r,'Restore now',lambda:self.perform('Remove the Sentinel pause table?',lambda:pause(True)))
        self.pauseinfo=label(card,'','muted')
        label(p,'Local terminal recovery if needed','muted')
        label(p,'sudo nft delete table inet '+TABLE).set_selectable(True)
        p=page('Preferences','preferences-system-symbolic')
        for k,t in [('alerts','Notify about new public peers and wildcard listeners'),('keep','Keep monitoring after the window closes'),('auto','Start hidden at login')]:
            c=add(p,Gtk.CheckButton(label=t));c.set_active(AUTO.exists() if k=='auto' else self.cfg.get(k,False))
            c.connect('toggled',self.option,k)
        label(p,'Reopen Sentinel from Applications to show a hidden window. Desktop alerts are rate limited. History stays local, including IP addresses. No packet contents are collected.','muted')
        deps=[p for p in [PK,UFW,NFT,FP,'/usr/bin/ss','/usr/bin/unshare'] if not os.access(p,os.X_OK)]
        label(p,'Optional tools missing   ·   '+', '.join(deps) if deps else 'All command-line tools found.','muted')
        add(rail,box(),True);button(rail,'Quit Sentinel',self.exit,'nav','application-exit-symbolic')
        self.status=label(body,'Starting local monitor…','muted')
        self.go('Connections');self.listapps();root.show_all()
        if not self.bg:w.show()
        self.poll();GLib.timeout_add_seconds(3,self.poll)
    def go(self,t):
        self.title.set_text(t);self.stack.set_visible_child_name(t)
        for name,b in self.nav.items():
            ctx=b.get_style_context();(ctx.add_class if name==t else ctx.remove_class)('active')
    def close(self,*args):
        if self.busy:self.status.set_text('Wait for the current action.');return True
        if self.cfg.get('keep'):self.w.hide();return True
        self.quit();return True
    def exit(self):
        if not self.busy:self.quit()
    def option(self,w,k):
        try:
            if k=='auto':
                need(read(AUTO) in (None,launcher(True)),'Existing login entry left alone')
                put(AUTO,launcher(True) if w.get_active() else None)
            else:
                self.cfg[k]=w.get_active();save(STATE/'options.json',self.cfg)
        except Exception as e:self.status.set_text(str(e))
    def sync(self):
        self.rules=load(RULES,[]);self.managed.remove_all()
        for rule in self.rules:self.managed.append_text(' '.join(rule))
        self.managed.set_active(0)
    def perform(self,question,fn,local=False):
        if self.busy:return
        if question:
            d=Gtk.MessageDialog(transient_for=self.w,modal=True,message_type=Gtk.MessageType.WARNING,buttons=Gtk.ButtonsType.OK_CANCEL,text=question)
            ok=d.run()==Gtk.ResponseType.OK;d.destroy()
            if not ok:return
        self.busy=True;self.status.set_text('Working…')
        fw=self.stack.get_visible_child_name()=='Firewall'
        def done(msg):
            self.busy=False;self.status.set_text(msg.splitlines()[0][:115] if msg else 'Done')
            if fw:self.out.get_buffer().set_text(msg)
            self.sync()
            if self.stack.get_visible_child_name()=='App access':self.listapps()
            return False
        def work():
            try:msg=fn() or 'Done'
            except Exception as e:msg='Failed · '+str(e)
            GLib.idle_add(done,msg)
        if local:work()
        else:threading.Thread(target=work,daemon=True).start()
    def clear(self):
        self.monitor.history.clear();save(HISTORY,[]);self.events.clear();return 'History cleared'
    def listapps(self):
        try:
            items=menus();note='Select an app and restart it after changes.' if items else 'No Flatpak apps found.'
        except Exception as e:items=[];note=str(e)
        selected=self.choose.get_active_text()
        self.choose.remove_all()
        managed=[p.name[6:-5] for p in STATE.glob('block-*.json')]
        names=sorted(set(items+managed))
        for name in names:self.choose.append_text(name)
        self.choose.set_active(names.index(selected) if selected in names else 0);self.fpstatus.set_text('Managed · '+', '.join(managed) if managed else note)
    def flat(self,restore):
        n=self.choose.get_active_text()
        if n:self.perform(('Restore previous permissions for ' if restore else 'Block direct networking for ')+n+'?',lambda:appblock(n,restore))
    def pick(self):
        d=Gtk.FileChooserDialog(title='Select trusted program',transient_for=self.w,action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Choose',Gtk.ResponseType.OK)
        d.set_current_folder('/usr/bin');ok=d.run()==Gtk.ResponseType.OK;name=d.get_filename();d.destroy()
        if ok and name:self.perform('Launch offline?\n'+name,lambda:isolated(Path(name)))
    def rule(self,remove,syn=False):
        try:
            if remove:
                i=self.managed.get_active();need(i>=0,'Select a managed rule');r=self.rules[i]
            elif syn:r=policy('allow','8765','tcp','192.168.1.0/24')
            else:r=policy(self.verb.get_active_text(),self.port.get_text(),self.proto.get_active_text(),self.source.get_text())
            self.perform(('Delete this rule?' if remove else 'Add this persistent rule on wlo1?')+'\n'+' '.join(r),lambda:ruleset(r,remove))
        except Exception as e:self.status.set_text(str(e))
    def fill(self,model,rows):
        model.clear()
        for row in rows:model.append(row)
    def filter(self):
        q=self.search.get_text().lower()
        self.fill(self.live,[r for r in self.rows if q in ' '.join(r).lower()][:1500])
    def poll(self):
        if self.polling:return True
        self.polling=True
        def finish(raw,net,err):
            self.polling=False
            try:
                if err:raise ValueError(err)
                self.rows,apps,ifs,total,news=self.monitor.sample(raw,net,time.monotonic())
                if self.w.get_visible():
                    self.filter();self.fill(self.usage,apps);self.fill(self.interfaces,ifs);self.fill(self.events,self.monitor.history)
                for l,t in zip(self.nums,[fmt(v)+'/s' for v in total]+[str(len(self.rows))]):l.set_text(t)
                if self.cfg.get('alerts') and news and time.monotonic()-self.last_alert>20:
                    note=Gio.Notification.new('Sentinel · New activity');note.set_body(news[0]+(f' (+{len(news)-1})' if len(news)>1 else ''))
                    self.send_notification('activity',note);self.last_alert=time.monotonic()
                rem=int(read(STATE/'pause') or 0)-int(time.time())
                self.pauseinfo.set_text(f'Estimated time left · {rem}s' if rem>0 else 'Expired · use Restore to clean up' if (STATE/'pause').exists() else 'No local pause recorded')
                if self.status.get_text().startswith(('Starting','Monitor unavailable')):self.status.set_text('Monitoring locally   ·   Up to 1,500 sockets shown')
            except Exception as e:
                self.rows=[];self.live.clear();self.usage.clear();self.interfaces.clear()
                for l in self.nums:l.set_text('—')
                self.status.set_text('Monitor unavailable · '+str(e)[:100])
            return False
        def worker():
            try:GLib.idle_add(finish,run(['/usr/bin/ss','-H','-tuanpeiO']),counters(),None)
            except Exception as e:GLib.idle_add(finish,'',{},str(e))
        threading.Thread(target=worker,daemon=True).start();return True
if __name__=='__main__':
    try:
        need(os.getuid()!=0,'Run as your desktop user without sudo.')
        args=sys.argv[1:]
        if args in (['--open'],['--background']):sys.exit(Sentinel(args==['--background']).run([sys.argv[0]]))
        need(args in ([],['--undo'],['--check']),'Use --check, --open or --undo')
        if args==['--check']:
            for cmd in ('/usr/bin/ss',PK,UFW,NFT,FP,'/usr/bin/unshare'):print(cmd,'OK' if os.access(cmd,os.X_OK) else 'unavailable')
        else:
            STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
            with open(STATE/'install.lock','a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                if os.environ.get('DBUS_SESSION_BUS_ADDRESS'):
                    bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
                    active=bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','NameHasOwner',GLib.Variant('(s)',('com.hexane.Sentinel',)),None,Gio.DBusCallFlags.NONE,2000,None).unpack()[0]
                    need(not active,'Quit Sentinel before installing or removing.')
                install(bool(args))
    except Exception as e:sys.exit('Sentinel · '+str(e))
