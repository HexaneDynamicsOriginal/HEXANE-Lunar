"""Lunar 4 settings and read-only battery inspector. Loaded by HEXANE Settings."""
from pathlib import Path
import time,threading,io,math
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gio,GLib,Gtk,GdkPixbuf
ROOT=Path(GLib.get_user_data_dir())/'gnome-shell/extensions'
TASK='org.gnome.shell.extensions.zorin-taskbar'
UUID='lunar-motion@hexane.local'
PREF='org.gnome.shell.extensions.hexane-lunar-motion'
def settings(name):
    base=Gio.SettingsSchemaSource.get_default()
    schema=base.lookup(name,True)
    if not schema or name==PREF:
        folder=UUID if name==PREF else 'zorin-taskbar@zorinos.com'
        for d in [GLib.get_user_data_dir(),*GLib.get_system_data_dirs()]:
            path=Path(d)/'gnome-shell/extensions'/folder/'schemas'
            if not (path/'gschemas.compiled').is_file():continue
            src=Gio.SettingsSchemaSource.new_from_directory(str(path),base,False)
            schema=src.lookup(name,False)
            if schema:break
    if schema:return Gio.Settings.new_full(schema,None,None)
    return None

def physical(folder=Path('/sys/class/power_supply')):
    def get(p):
        try:return p.read_text().strip()
        except OSError:return ''
    for d in sorted(folder.glob('*')):
        if get(d/'type')!='Battery' or get(d/'scope')=='Device' or get(d/'present')=='0':continue
        def n(key):
            try:return max(0,int(get(d/key)))
            except ValueError:return 0
        st={'Charging':1,'Discharging':2,'Empty':3,'Full':4,'Not charging':5}.get(get(d/'status'),0)
        b={'State':st,'Percentage':n('capacity') if get(d/'capacity') else None,'NativePath':d.name}
        for k,v in [('Energy','energy_now'),('EnergyFull','energy_full'),('EnergyFullDesign','energy_full_design'),('EnergyRate','power_now')]:
            b[k]=n(v)/1e6
        if not b['EnergyRate']:b['EnergyRate']=n('current_now')*n('voltage_now')/1e12
        if not get(d/'energy_now'):b.pop('Energy')
        if n('charge_full_design') and n('charge_full'):
            b['Health']=100*n('charge_full')/n('charge_full_design')
        if n('charge_now') and n('current_now'):
            left=n('charge_now') if st==2 else n('charge_full')-n('charge_now')
            if left>0:b['ChargeETA']=3600*left/n('current_now')
        if n('cycle_count'):b['ChargeCycles']=n('cycle_count')
        return b
    return {}

def power(history=True):
    fallback=physical()
    props={};points=[]
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SYSTEM,None)
        name='org.freedesktop.UPower';dev=name+'.Device'
        def call(path,iface,method,params=None):
            return bus.call_sync(name,path,iface,method,params,None,Gio.DBusCallFlags.NO_AUTO_START,1600,None).unpack()[0]
        devices=call('/org/freedesktop/UPower',name,'EnumerateDevices')
        for path in sorted(devices,key=lambda p:('battery_BAT' not in p,p)):
            if '/battery_' not in path:continue
            try:info=call(path,'org.freedesktop.DBus.Properties','GetAll',GLib.Variant('(s)',(dev,)))
            except GLib.Error:continue
            if info.get('Type')!=2 or not info.get('PowerSupply') or not info.get('IsPresent'):continue
            if fallback and Path(info.get('NativePath','')).name!=fallback.get('NativePath'):fallback={}
            props=info
            if history and info.get('HasHistory'):
                points=call(path,dev,'GetHistory',GLib.Variant('(suu)',('charge',21600,360)))
            break
    except GLib.Error:pass
    return {**fallback,**props},points

def eta(s):
    if s<1 or s>604800 or not math.isfinite(s):return ''
    minutes=max(1,round(s/60));h,m=divmod(minutes,60)
    return (f'{h} h ' if h else '')+(f'{m} min' if m else '')
def describe(p):
    state=p.get('State',0)
    pct=p.get('Percentage')
    full=p.get('EnergyFull',0);design=p.get('EnergyFullDesign',0)
    health=100*full/design if full>0 and design>0 else p.get('Health',0)
    rate=p.get('EnergyRate',0)
    label={1:'Charging',2:'Discharging',3:'Empty',4:'Fully charged',5:'Plugged in · charging paused',6:'Pending discharge'}.get(state,'Battery')
    if not p:label='No laptop battery readings'
    if pct is not None and 0<=pct<=100:label+=f'   {pct:.0f}%'
    if state in (1,2):
        seconds=p.get('TimeToFull' if state==1 else 'TimeToEmpty',0)
        if seconds<=0 and rate>=.3 and full>0 and 'Energy' in p:
            amount=full-p['Energy'] if state==1 else p['Energy']
            if 0<amount<=full:seconds=3600*amount/rate
        duration=eta(seconds) or eta(p.get('ChargeETA',0))
        if duration:label+='   ·   ≈ '+duration.strip()+(' to full' if state==1 else ' left')
        else:label+='   ·   No time estimate yet'
    parts=[]
    if 0<health<=130:parts.append(f'Health {health:.1f}%')
    else:parts.append('Health unavailable')
    if full>0:parts.append(f'{full:.1f} Wh'+(f' / {design:.1f} Wh design' if design>0 else ' full'))
    if state in (1,2) and rate>0:parts.append(f'{rate:.1f} W')
    if p.get('ChargeCycles',0)>0:parts.append(str(p['ChargeCycles'])+' cycles')
    return label,'   ·   '.join(parts)
def series(samples,now):
    merged={}
    for t,v,s in samples:
        if now-21600<=t<=now and 0<=v<=100:merged[int(t)]=(float(v),s)
    return [(t,*merged[t]) for t in sorted(merged)]
def graph(points,now):
    import cairo
    sf=cairo.ImageSurface(cairo.FORMAT_ARGB32,1080,238)
    c=cairo.Context(sf);c.scale(2,2)
    def rgb(*args):c.set_source_rgb(*args)
    def text(x,y,s):
        c.move_to(x,y);c.show_text(s)
    def line(x,y,x2,y2):
        c.move_to(x,y);c.line_to(x2,y2);c.stroke()
    c.set_font_size(10);c.set_line_width(.7)
    for i in (0,50,100):
        y=91-i*.78;rgb(.64,.66,.72);text(0,y+3,str(i)+'%')
        rgb(.29,.3,.34);line(35,y,535,y)
    for i in range(4):
        rgb(.67,.68,.74);text(35+i*160,112,('6h ago','4h ago','2h ago','Now')[i])
    last=None
    for t,v,st in points:
        if st==0:last=None;continue
        x=535-500*(now-t)/21600;y=91-v*.78
        rgb(*((.48,.87,.71) if st==1 else (.85,.86,.91)))
        c.set_line_width(1.8)
        if last and t-last[0]<=1200:line(last[1],last[2],x,y)
        c.arc(x,y,1.35,0,math.tau);c.fill();last=(t,x,y)
    if sum(s!=0 for t,v,s in points)<2:
        rgb(.8,.82,.86);text(142,45,'Waiting for more battery history…')
    stream=io.BytesIO();sf.write_to_png(stream)
    return GdkPixbuf.Pixbuf.new_from_stream_at_scale(Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(stream.getvalue())),540,119,True,None)

def battery(w,api):
    pack,box,label=(api[k] for k in ('pack','box','label'))
    if len(w.stats)==5:
        old=w.stats[-1].get_parent()
        if old and old.get_parent()==w.pages[3]:
            old.set_no_show_all(True);old.hide()
    for item in w.pages[3].get_children():
        if isinstance(item,Gtk.Label) and item.get_text().startswith('Refreshes every two seconds'):
            item.set_text('Live readings every 2 seconds. Battery history comes from UPower.')
    wrap=pack(w.row(3),box(True,6),True)
    pack(wrap,label('BATTERY    /    6 HOURS','brand'))
    status=pack(wrap,label('Reading battery…'))
    info=pack(wrap,label('','hint'));info.set_line_wrap(True)
    chart=pack(wrap,Gtk.Image())
    note=pack(wrap,label('Silver · battery level     Mint · charging     Gaps · no samples','hint'))
    note.set_line_wrap(True)
    busy=False;alive=True;last=-100;history=[];recent=[];queried=0
    def finish(result):
        nonlocal busy,history,queried,last
        busy=False
        if not alive:return False
        if result is None:status.set_text('Battery data unavailable');return False
        p,points,ask=result
        now=int(time.time())
        if ask:history=points;queried=now
        top,detail=describe(p)
        status.set_text(top);info.set_text(detail)
        pct=p.get('Percentage')
        if pct is not None and (not recent or now-recent[-1][0]>=60 or pct!=recent[-1][1]):
            recent.append((now,pct,p.get('State',0)));del recent[:-500]
        samples=series(history+recent,now)
        try:chart.set_from_pixbuf(graph(samples,now))
        except Exception:note.set_text('Graph unavailable. Install python3-cairo to enable drawing.')
        return False
    def refresh():
        nonlocal last,busy
        if not alive or busy or w.stack.get_visible_child_name()!='3' or time.monotonic()-last<12:return
        busy=True;last=time.monotonic();ask=time.time()-queried>=180
        def worker():
            try:result=(*power(ask),ask)
            except Exception:result=None
            GLib.idle_add(finish,result)
        threading.Thread(target=worker,daemon=True).start()
    def dispose(*args):
        nonlocal alive
        alive=False
    w.connect('destroy',dispose)
    w.battery_refresh=refresh

def controls(w,api):
    pack,box,label,button=(api[k] for k in ('pack','box','label','button'))
    prefs=settings(PREF);task=settings(TASK)
    if not prefs:return
    w.motion4=prefs
    def heading(page,title,subtitle):
        box1=pack(w.pages[page],box(True,5))
        pack(box1,label(title,'brand')).set_margin_top(10)
        l=pack(box1,label(subtitle,'hint'));l.set_line_wrap(True)
    def switch(page,key,title,obj=prefs):
        if obj is None or not obj.props.settings_schema.has_key(key):return
        r=w.row(page);pack(r,label(title),True)
        sw=pack(r,Gtk.Switch());sw.set_valign(Gtk.Align.CENTER)
        sw.get_accessible().set_name(title)
        obj.bind(key,sw,'active',Gio.SettingsBindFlags.DEFAULT)
        return sw
    def slide(page,key,title,lo,hi,step,unit,obj=prefs):
        if obj is None or not obj.props.settings_schema.has_key(key):return
        r=w.row(page);pack(r,label(title)).set_size_request(158,-1)
        s=pack(r,Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,lo,hi,step),True)
        s.set_draw_value(False);s.set_value(obj.get_int(key));s.set_round_digits(0)
        s.get_accessible().set_name(title)
        v=pack(r,label('','val'));v.set_width_chars(7)
        def change(_):
            n=round(s.get_value());v.set_text(str(n)+unit)
            if n!=obj.get_int(key):obj.set_int(key,n)
        s.connect('value-changed',change);v.set_text(str(obj.get_int(key))+unit)
        s.set_sensitive(obj.is_writable(key))
    heading(0,'TASKBAR    /    LIVE','These controls save immediately. Hover over a running app to see its windows.')
    slide(0,'zoom','Hover size',100,128,1,'%')
    if task and task.props.settings_schema.has_key('show-window-previews'):
        switch(0,'show-window-previews','Live window previews',task)
        slide(0,'window-preview-size','Preview size',120,360,10,' px',task)
    else:pack(w.pages[0],label('Zorin preview settings unavailable.','hint'))
    heading(5,'MOTION    /    LIVE','These controls save immediately. Spring and minimise switches below still use Apply.')
    slide(5,'duration','Motion time',170,360,10,' ms')
    switch(5,'resize','Smooth maximise and restore')
    switch(5,'glass','Moon Grey notification cards')
    pack(w.pages[5],button('Test notification',lambda:Gio.Subprocess.new(['/usr/bin/notify-send','-a','HEXANE','Lunar','Your notification style is active.'],Gio.SubprocessFlags.NONE)) if Path('/usr/bin/notify-send').is_file() else label('Notifications follow Do Not Disturb.','hint'))
    background=Gio.Settings.new('org.gnome.desktop.background')
    dark=Gio.Settings.new('org.gnome.desktop.interface').get_string('color-scheme')=='prefer-dark'
    uri=background.get_string('picture-uri-dark' if dark else 'picture-uri')
    if '/selene-v1/luna-' not in uri:tip='Turn on Moon phase wallpaper under Lunar and click Apply.'
    elif background.get_string('picture-options')!='zoom':tip='Choose Zoom in the wallpaper settings to enable parallax.'
    else:tip='Move the pointer on the bare desktop. Parallax pauses while windows are visible.'
    heading(1,'SELENE    /    LIVE',tip)
    switch(1,'depth','Moon and star parallax')
    slide(1,'distance','Moon travel',2,13,1,' px')
    switch(1,'unplugged','Also run on battery')
    battery(w,api)
