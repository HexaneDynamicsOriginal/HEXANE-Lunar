"""Build an isolated Moon Grey preview from the Lunar 2026.12.30.4 tree."""
from pathlib import Path
import ast,base64,hashlib,re,shutil,subprocess,sys,tempfile,zipfile,zlib
ROOT=Path(__file__).resolve().parents[1]
# Shared roles, followed by the corresponding literals in the original styles.
roles={
'121318':'101115 111318 101217 10141d 111317 070d1d 101012 101a2b 111620 151720 101d35 17181d 111217 050608',
'1B1E26':'17191f 1b1e25 181b23 1b2331 1e2128 0f1b38 191b20 1d1e24 1e1f26 23242c',
'252832':'303139 292d36 22262f 283447 292d35 060b18 202228 23354e 24272e 30313a 2d2e36 2d2f37 26272e',
'343844':'30343e 383d49 353945 30323a 303440 354256 30343c 353a42 415675 2b2d35 2e3038 303239 353a44 41485b',
'404655':'393e4a 343948 364965 404855 303640 345477 373942 393b44',
'C4CFE5':'d3d5dc cbd1df d4def7 96b3e4 accafe c6dcff bed7ff acbfdf c3d6f7 2563eb 83cfff a9d6ff 93c5fd d4d6e0 d3d6e0 cfd5e3',
'F0F2F5':'eef0f6 f4f5fa edf3ff ebf2ff eef4ff e5e8ed e6eefc f0f1f5 eceef3 f2f6ff f5f8ff eaecf2',
'9CA3AF':'aab1bf aab0be b5c1d5 b7bfcd 93a7d1 a9bad2 969aa3 a3a6b1 a5a9b6 a8abb6',
'E1E8F6':'3b82f6 e2ebff'}
colors={v:'#'+k for k,vs in roles.items() for v in vs.split()}
def paint(s):
    return re.sub(r'#([0-9a-fA-F]{6})\b',lambda m:colors.get(m[1].lower(),m[0]),s)
header="""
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
def gtk(s,widget,anchor):
    if 'STYLE=' in s and widget=='self' and 'HEXANE Settings' in s:
        m=re.search('^STYLE=(.*)$',s,re.M)
        css=paint(ast.literal_eval(m[1])).replace('.hx .side {background:#121318','.hx .side {background:#1B1E26')
        value=repr(css+header)
    else:
        m=re.search(r'(?:load_from_data\(|(?:APP_)?CSS\s*=\s*)b"""(.*?)"""',s,re.S)
        css=paint(m[1]).replace('79, 140, 255','196, 207, 229').replace('120, 162, 255','196, 207, 229')
        if 'btn-primary' in css:
            css=css.replace('999px','10px')+'\nbutton.btn-primary, button.btn-primary label {color:#121318;}\nbutton.btn-secondary {background:#252832;}'
        css=css.replace('border-radius:22px','border-radius:14px').replace('border-radius:18px','border-radius:14px')
        value=css+header
    s=s[:m.start(1)]+value+s[m.end(1):]
    import gi
    gi.require_version('Gtk','3.0')
    from gi.repository import Gtk
    Gtk.CssProvider().load_from_data((css+header).encode())
    lines=s.splitlines(True)
    i,=[i for i,l in enumerate(lines) if anchor in l]
    indent=re.match(r' *',lines[i])[0]
    lines.insert(i+1,''.join(indent+l+'\n' for l in [
        f'moon_bar = Gtk.HeaderBar(title={widget}.get_title(), show_close_button=True)',
        "moon_bar.get_style_context().add_class('moon')",
        "moon_bar.set_decoration_layout(':minimize,maximize,close')",
        f'{widget}.set_titlebar(moon_bar)','moon_bar.show()']))
    return ''.join(lines)
def build(root):
    for name,w,anchor in [
        ('source/settings','self',"super().__init__(application=app,title='HEXANE Settings'"),
        ('source/recovery','w','w=Gtk.Window(title='),
        ('setup/main.py','win','win=Gtk.Window(title='),
        ('optional/hexane-sentinel-2.py','w','w=self.w=Gtk.ApplicationWindow'),
        ('apps/Study-Shield/study_shield_ui.py','self','self.set_position(Gtk.WindowPosition.CENTER)'),
        ('apps/JARVIS/jarvis-gemini-api.py','w','w=self.w=Gtk.ApplicationWindow')]:
        p=root/name
        s=gtk(p.read_text(),w,anchor)
        if name=='setup/main.py':s=s.replace('2026.12.30.4','2026.12.30.4 Moon Grey R2')
        if name=='source/settings':
            s=s.replace('self.canvas(left,680)','self.canvas(left,min(680,max(320,self.get_default_size()[1]-260)))')
            s=s.replace("heading(self.list,'Quick access',12)","heading(self.list,'Quick access',4)")
        compile(s,name,'exec')
        p.write_text(s)
    v=root/'apps/JARVIS/jarvis-voice.py'
    s=v.read_text()
    m=re.search("NEW=zlib.decompress.*?b'([^']+)'",s)
    voice=gtk(zlib.decompress(base64.b64decode(m[1])).decode(),'w','w=self.w=Gtk.ApplicationWindow')
    compile(voice,'voice','exec')
    s=s.replace(m[1],base64.b64encode(zlib.compress(voice.encode(),9)).decode())
    v.write_text(re.sub("OLD='[a-f0-9]+'","OLD='"+hashlib.sha256(p.read_bytes()).hexdigest()+"'",s))
    q=root/'apps/PULSE/pulse.py'
    a,rest=q.read_text().split("setStyleSheet('''")
    css,b=rest.split("''')",1)
    css=paint(css).replace('#467f9e','#596783').replace('#203644','#343844')
    css+=' QPushButton:checked {background:#C4CFE5;color:#121318} QPushButton:checked:hover {background:#E1E8F6} QProgressBar {color:#F0F2F5}'
    frame=(ROOT/'tools/moon_frame.py').read_text()
    a=a.replace('class Window(QMainWindow):',frame+'\nclass Window(QMainWindow):')
    a=a.replace('self.setCentralWidget(root)', 'self.setCentralWidget(MoonFrame(self,root))')
    css+="""
    QWidget#moonHeader {background:#1B1E26;border-bottom:1px solid #343844}
    QWidget#moonHeader QLabel {font-size:14px;font-weight:700}
    QWidget#moonHeader QPushButton {background:#343844;color:#F0F2F5;min-width:0;padding:0;text-align:center;font-size:17px;font-weight:600;border-radius:9px}
    QWidget#moonHeader QPushButton:hover {background:#505666}
    QWidget#moonHeader QPushButton:pressed {background:#424959}
    QWidget#moonHeader QPushButton#moonClose:hover {background:#94364A}
    QWidget#moonHeader QPushButton:focus {border:1px solid #C4CFE5}
    """
    q.write_text(a+"setStyleSheet('''"+css+"''')"+b)
    pulse=root/'source/Hexane-Pulse-Apex.pyz'
    with zipfile.ZipFile(pulse) as z: infos=z.infolist()
    with zipfile.ZipFile(pulse,'w') as z:
        for info in infos:z.writestr(info,(q.parent/info.filename).read_bytes())
    for path in ['apps/Focus-YouTube/popup.css','source/ext/orbit-power@hexane.local/stylesheet.css']:
        f=root/path
        f.write_text(paint(f.read_text()).replace('13,14,18,0.97','18,19,24,0.97'))
    for tool in ['build','build_setup','check','test_apps','test_setup']:
        subprocess.run([sys.executable,'-I',root/'tools'/(tool+'.py')],cwd=root,check=True)
    with zipfile.ZipFile(ROOT/'Lunar-Setup.pyz') as old,zipfile.ZipFile(root/'Lunar-Setup.pyz') as new:
        assert new.read('synapse.pyz')==old.read('synapse.pyz')
    target=ROOT/'Lunar-Moon-Grey-R2.pyz'
    shutil.copyfile(root/'Lunar-Setup.pyz',target)
    target.with_suffix('.sha256').write_text(hashlib.sha256(target.read_bytes()).hexdigest()+'  '+target.name+'\n')
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for d in ['apps','source','tools','optional','setup','LICENSES']:shutil.copytree(ROOT/d,root/d)
        shutil.copy(ROOT/'LICENSE',root)
        build(root)
