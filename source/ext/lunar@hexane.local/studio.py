"""Helpers for Lunar 2. Power measurements exist only for the life of the popover."""
import json,os,sys,time,math,tempfile,random,colorsys,fcntl
from pathlib import Path

def cpu():
    t=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    return sum(t),t[3]+t[4]

def thermal():
    for p in Path('/sys/class/thermal').glob('thermal_zone*'):
        try:
            if (p/'type').read_text().strip()=='x86_pkg_temp':return round(int((p/'temp').read_text())/1000)
        except (OSError,ValueError):pass
    for p in Path('/sys/class/hwmon').glob('hwmon*'):
        try:
            if (p/'name').read_text().strip() in ('coretemp','k10temp'):return round(int((p/'temp1_input').read_text())/1000)
        except (OSError,ValueError):pass
    return None
def sample(before):
    now=cpu()
    usage=round(100*(1-(now[1]-before[1])/max(1,now[0]-before[0])))
    mem={k.split(':')[0]:int(k.split()[1]) for k in Path('/proc/meminfo').read_text().splitlines()}
    used=round(100*(1-mem['MemAvailable']/mem['MemTotal']))
    return now,[min(100,max(0,usage)),used,thermal()]
def pulse():
    prev=cpu()
    time.sleep(.18)
    while os.getppid()!=1:
        prev,data=sample(prev)
        print(json.dumps(data),flush=True)
        time.sleep(2)
def palette(pix):
    pic=pix.scale_simple(38,24,2)
    data=pic.get_pixels(); step=pic.get_n_channels()
    bins={}
    for y in range(24):
        for x in range(38):
            i=y*pic.get_rowstride()+x*step
            if step==4 and data[i+3]<128:continue
            h,s,v=colorsys.rgb_to_hsv(*(c/255 for c in data[i:i+3]))
            if s<.08 or v<.1:continue
            k=round(h*36)%36
            bins[k]=bins.get(k,0)+v*s
    hue=max(bins,key=bins.get)/36 if bins else .602
    return [round(c*255) for c in colorsys.hsv_to_rgb(hue,.31,.99)]
def angle(t):
    # Truncated solar and lunar ecliptic longitudes, days since J2000.0
    d=t/86400-10957.5
    s=lambda x:math.sin(math.radians(x%360))
    m=357.5291+.98560028*d
    p=134.9634+13.06499295*d
    a=297.8502+12.19074912*d
    f=93.2721+13.22935024*d
    delta=(a+6.289*s(p)+1.274*s(2*a-p)+.658*s(2*a)+.214*s(2*p)
        -2.101*s(m)-.114*s(2*f)+.059*s(2*a-2*p)+.057*s(2*a-m-p)
        +.053*s(2*a+p)+.046*s(2*a-m)+.041*s(m-p)-.035*s(a)
        -.031*s(m+p)-.020*s(2*m))
    return math.radians(delta%360)

def valid_phase(path):
    import gi
    gi.require_version('GdkPixbuf','2.0')
    from gi.repository import GdkPixbuf,GLib
    try:
        if path.is_symlink() or not path.is_file():return False
        with path.open('rb') as f:
            if f.read(2)!=bytes.fromhex('ffd8'):return False
            f.seek(-2,2)
            if f.read()!=bytes.fromhex('ffd9'):return False
        if GdkPixbuf.Pixbuf.get_file_info(str(path))[1:]!=(3840,2160):return False
        return GdkPixbuf.Pixbuf.new_from_file(str(path)) is not None
    except (GLib.Error,OSError,ValueError):
        return False

def selene(home):
    import subprocess
    work=home/'selene-v1'
    bucket=int(time.time()//21600)
    file=work/('luna-%d.jpg'%bucket)
    previous=work/('luna-%d.jpg'%(bucket-1))
    if not valid_phase(file):
        try:
            with tempfile.NamedTemporaryFile(dir=work,suffix='.jpg',delete=False) as tmp:
                temp=Path(tmp.name)
            try:
                with (work/'relief').open('rb') as inp:
                    subprocess.run([str(work/'render'),str(angle(bucket*21600+10800)),str(temp)],stdin=inp,check=True,timeout=35)
                if not valid_phase(temp):raise ValueError('Invalid Selene JPEG')
                with temp.open('rb') as f:os.fsync(f.fileno())
                os.replace(temp,file)
            finally:temp.unlink(missing_ok=True)
        except (OSError,ValueError,subprocess.SubprocessError):
            if valid_phase(previous):return previous
            raise
    return file

def save(p,b):
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as tmp:tmp.write(b)
    os.replace(tmp.name,p)

def appearance(reset=False):
    import gi
    gi.require_version('GdkPixbuf','2.0')
    from gi.repository import Gio,GLib,GdkPixbuf
    home=Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'hexane-lunar'
    cfg=Path(GLib.get_user_config_dir())/'hexane-settings/lunar.json'
    prefs={} if reset else json.loads(cfg.read_text())
    home.mkdir(exist_ok=True,parents=True)
    marker=home/'studio-v2.json'
    lock=(home/'studio-v2.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX)
    bg=Gio.Settings.new('org.gnome.desktop.background')
    screen=Gio.Settings.new('org.gnome.desktop.screensaver')
    ui=Gio.Settings.new('org.gnome.desktop.interface')
    history=json.loads(marker.read_text()) if marker.exists() else {}
    def change(g,key,value):
        if not g.props.settings_schema.has_key(key) or not g.is_writable(key):return
        tag=g.props.settings_schema.get_id()+'/'+key
        now=g.get_string(key)
        old=history.get(tag)
        if old and old[1]!=now:
            # The user chose a different value externally. Do not take it back.
            if value is None:history.pop(tag,None)
            return
        if value is None:
            if old:
                if old[0] is None:g.reset(key)
                else:g.set_string(key,old[0])
                history.pop(tag,None)
        elif now!=value:
            prior=g.get_user_value(key)
            history[tag]=[old[0] if old else prior.unpack() if prior else None,value]
            save(marker,json.dumps(history).encode())
            g.set_string(key,value)
    uri=None
    if prefs.get('moon') is True:
        file=selene(home)
        uri=file.as_uri()
    for name in ('picture-uri','picture-uri-dark'):change(bg,name,uri)
    dark=ui.get_string('color-scheme')=='prefer-dark'
    wallpaper=(bg.get_string('picture-uri-dark') if dark and bg.props.settings_schema.has_key('picture-uri-dark') else '') or bg.get_string('picture-uri')
    change(screen,'picture-uri',wallpaper if not reset and prefs.get('lockMatch',True) and wallpaper.startswith('file:///') else None)
    font=None
    if prefs.get('unify') is True:
        import subprocess
        for family in ('Inter','Cantarell','Ubuntu','DejaVu Sans'):
            if family in subprocess.check_output(['/usr/bin/fc-match','-f','%{family}',family],timeout=3,text=True).split(','):
                size=ui.get_string('font-name').split()[-1]
                font=family+' '+(size if size.replace('.','',1).isnumeric() else '11');break
    change(ui,'font-name',font)
    rgb=[188,211,255]
    if not reset and prefs.get('accent',True) and wallpaper.startswith('file:///'):
        try:
            p=Path(Gio.File.new_for_uri(wallpaper).get_path())
            if p.is_file() and p.stat().st_size<60*1024**2:rgb=palette(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(p),112,70,True))
        except Exception:pass
    if ui.props.settings_schema.has_key('accent-color'):
        hues={'blue':213,'teal':175,'green':128,'yellow':52,'orange':30,'red':1,'pink':330,'purple':278}
        h=colorsys.rgb_to_hsv(*rgb)[0]*360
        pick=min(hues,key=lambda k:abs((h-hues[k]+180)%360-180))
        change(ui,'accent-color',pick if not reset and prefs.get('accent',True) else None)
    Gio.Settings.sync()
    # Only prune after preferences are committed. A failed update must
    # leave the last selected image available for the next login.
    if uri:
        keep={g.get_string(key) for g,key in ((bg,'picture-uri'),(bg,'picture-uri-dark'),(screen,'picture-uri'))
              if g.props.settings_schema.has_key(key)}
        for old in file.parent.glob('luna-*.jpg'):
            if old.stem[5:].isdigit() and int(old.stem[5:])<int(file.stem[5:])-1 and old.as_uri() not in keep:
                old.unlink(missing_ok=True)
    if history:save(marker,json.dumps(history).encode())
    else:marker.unlink(missing_ok=True)
    return rgb

if __name__=='__main__':
    if sys.argv[1]=='pulse':
        try:pulse()
        except (OSError,KeyboardInterrupt):pass
    elif sys.argv[1] in ('appearance','restore'):
        print(json.dumps(appearance(sys.argv[1]=='restore')))
