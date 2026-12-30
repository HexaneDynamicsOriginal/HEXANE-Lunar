import sys, os, time, glob, shutil, subprocess, json, tempfile, csv
from pathlib import Path
from collections import deque
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,QStackedWidget,QTableWidget,QTableWidgetItem,QHeaderView,QLineEdit,QScrollArea,QSystemTrayIcon,QMenu,QStyle,QComboBox,QSpinBox,QCheckBox,QFileDialog,QMessageBox)
from PySide6.QtCore import Qt,QTimer,QThread,Signal,QSettings,QStandardPaths,QLockFile
from PySide6.QtGui import QPainter,QColor,QPen,QPainterPath,QIcon
from PySide6.QtWidgets import QProgressBar
import psutil as p

def read(path):
    try:return Path(path).read_text().strip()
    except OSError:return None

def num(path):
    try:return float(read(path))
    except (ValueError,TypeError):return None

def fmt(v,unit='',digits=1):return 'Unavailable' if v is None else f'{v:.{digits}f}{unit}'
def size(v):
    for u in ('B','KiB','MiB','GiB','TiB'):
        if abs(v)<1024 or u=='TiB':return f'{v:.1f} {u}'
        v/=1024

def optional_sensor(name, fallback=None):
    try:
        return getattr(p,name)()
    except (AttributeError, OSError, NotImplementedError, p.Error, ValueError):
        return fallback

class Sampler(QThread):
    sample=Signal(object)
    def run(self):
        p.cpu_percent(percpu=True); previous=None; tick=0; procs={}; smart='Not checked'
        while not self.isInterruptionRequested():
            now=time.monotonic(); cores=p.cpu_percent(percpu=True); ram=p.virtual_memory(); swap=p.swap_memory(); bat=optional_sensor("sensors_battery"); freq=optional_sensor("cpu_freq"); disk=optional_sensor("disk_io_counters"); net=optional_sensor("net_io_counters"); rates=[0]*4
            if previous:
                t,d,n=previous; dt=max(.01,now-t)
                if disk and d:rates[:2]=[max(0,(disk.read_bytes-d.read_bytes)/dt),max(0,(disk.write_bytes-d.write_bytes)/dt)]
                if net and n:rates[2:]=[max(0,(net.bytes_recv-n.bytes_recv)/dt),max(0,(net.bytes_sent-n.bytes_sent)/dt)]
            previous=(now,disk,net)
            temps=[]
            for name,items in optional_sensor("sensors_temperatures", {}).items():
                for item in items:temps.append((name,item.label,item.current))
            cpu_temp=next((v for n,l,v in temps if n=='coretemp' and 'Package' in l),None)
            gpu=None; gf=None
            for card in glob.glob('/sys/class/drm/card[0-9]*'):
                if not Path(card).name[4:].isdigit() or read(card+'/device/vendor')!='0x8086':continue
                gpu=num(card+'/device/gpu_busy_percent'); gf=num(card+'/gt_cur_freq_mhz')
                if gf is None:gf=num(card+'/gt/gt0/rps_cur_freq_mhz')
                break
            gpu_extra={}
            try:
                j=json.loads(Path('/run/hexane-pulse-gpu/telemetry.json').read_text())
                if 0 <= time.monotonic()-j['monotonic'] < 5:
                    if isinstance(j.get('engines'),dict):gpu_extra=j; gpu=j['engines'].get('Render/3D',gpu)
            except (OSError,ValueError,KeyError,TypeError):pass
            bp=next(iter(glob.glob('/sys/class/power_supply/BAT*')),None); health=watts=None
            if bp:
                for prefix in ('energy','charge'):
                    full=num(bp+'/'+prefix+'_full'); design=num(bp+'/'+prefix+'_full_design')
                    if full is not None and design and design>0:health=100*full/design;break
                power=num(bp+'/power_now'); current=num(bp+'/current_now'); voltage=num(bp+'/voltage_now')
                if power is not None:watts=abs(power)/1e6
                elif current is not None and voltage is not None:watts=abs(current*voltage)/1e12
            if watts is None and bp and shutil.which('upower') and tick%5==0:
                try:
                    import re
                    devices=subprocess.run(['upower','-e'],capture_output=True,text=True,timeout=1).stdout.splitlines();device=next((x for x in devices if x.rsplit('/',1)[-1]=='battery_'+Path(bp).name),None)
                    info=subprocess.run(['upower','-i',device],capture_output=True,text=True,timeout=1).stdout if device else '';match=re.search(r'energy-rate:\s*([0-9.]+) W',info);self.upower_watts=float(match[1]) if match else None
                except (OSError,ValueError,subprocess.TimeoutExpired):self.upower_watts=None
            if watts is None:watts=getattr(self,'upower_watts',None)
            rows=[]
            if tick%3==0:
                new={}
                for proc in p.process_iter(['pid','name','memory_info','create_time']):
                    try:
                        key=(proc.pid,proc.info['create_time']); old=procs.get(key,proc); cpu=old.cpu_percent(); new[key]=old
                        rows.append((proc.pid,proc.info['name'] or '?',cpu,proc.info['memory_info'].rss if proc.info['memory_info'] else 0,key[1]))
                    except (p.NoSuchProcess,p.AccessDenied,p.ZombieProcess):pass
                procs=new; self.rows=rows
            parts=[]
            for part in optional_sensor("disk_partitions", []):
                if part.device.startswith("/dev/loop") or part.fstype in ("squashfs","tmpfs","overlay"):continue
                try:
                    u=p.disk_usage(part.mountpoint);parts.append((part.device,part.mountpoint,part.fstype,u))
                except OSError:pass
            if tick%60==0:
                smart='SMART unavailable without supported device access / smartctl'
                if shutil.which('smartctl'):
                    results=[]
                    for dev in sorted(glob.glob('/dev/nvme[0-9]')+glob.glob('/dev/sd[a-z]')):
                        try:
                            r=subprocess.run(['smartctl','-H','-j',dev],capture_output=True,text=True,timeout=2); j=json.loads(r.stdout); status=j.get('smart_status',{}).get('passed');results.append(dev+': '+('PASSED' if status is True else 'FAILED' if status is False else 'Unavailable'))
                        except (OSError,ValueError,subprocess.TimeoutExpired):pass
                    if results:smart=' | '.join(results)
            self.sample.emit(dict(cpu=sum(cores)/max(1,len(cores)),cores=cores,ram=ram,swap=swap,bat=bat,freq=freq,temp=cpu_temp,temps=temps,gpu=gpu,gf=gf,gpu_extra=gpu_extra,health=health,watts=watts,rates=rates,net=net,parts=parts,rows=getattr(self,'rows',[]),smart=smart))
            tick+=1
            for _ in range(10):
                if self.isInterruptionRequested():return
                self.msleep(100)

class Graph(QWidget):
    def __init__(self):super().__init__();self.setMinimumHeight(155);self.data=[deque(maxlen=60) for _ in range(3)]
    def add(self,*values):
        for d,v in zip(self.data,values):d.append(v)
        self.update()
    def add_rates(self,a,b):
        if not hasattr(self,'raw'):self.raw=deque(maxlen=60)
        self.raw.append((a,b));peak=max(1,max(max(pair) for pair in self.raw));self.data=[deque((pair[i]*100/peak for pair in self.raw),maxlen=60) for i in range(2)];self.update()
    def paintEvent(self,event):
        q=QPainter(self);q.setRenderHint(QPainter.RenderHint.Antialiasing);w=self.width();h=self.height();q.fillRect(self.rect(),QColor('#191b20'))
        q.setPen(QPen(QColor('#30343c'),1))
        for i in range(5):q.drawLine(0,int(i*(h-1)/4),w,int(i*(h-1)/4))
        for data,color in zip(self.data,['#83cfff','#9ed7bc','#b4a0ed']):
            path=QPainterPath();started=False
            for i,v in enumerate(data):
                if v is None:started=False;continue
                x=(60-len(data)+i)*(w-1)/59;y=(h-1)*(1-max(0,min(100,v))/100)
                if started:path.lineTo(x,y)
                else:path.moveTo(x,y);started=True
            q.setPen(QPen(QColor(color),2));q.drawPath(path)

class Gauge(QWidget):
    def __init__(self,color):
        super().__init__();self.color=color;self.value=None;self.setFixedSize(86,86)
    def setValue(self,v):self.value=v;self.update()
    def paintEvent(self,e):
        q=QPainter(self);q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.setPen(QPen(QColor('#343943'),7));q.drawEllipse(8,8,70,70)
        if self.value is not None:
            pen=QPen(QColor(self.color),7);pen.setCapStyle(Qt.PenCapStyle.RoundCap);q.setPen(pen);q.drawArc(8,8,70,70,90*16,-int(360*16*min(100,max(0,self.value))/100))
        q.setPen(QColor('#e5e8ed'));q.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'—' if self.value is None else f'{self.value:.0f}%')

"""PULSE window chrome, embedded by build_moon before packaging."""
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout
from PySide6.QtCore import Qt, QEvent


class MoonTitle(QWidget):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.setObjectName('moonHeader')
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(8)
        row.addSpacing(106)
        title = QLabel(host.windowTitle())
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(title, 1)
        for name, glyph, action in [('Minimise', '−', host.showMinimized),
                                    ('Maximise', '□', self.toggle),
                                    ('Close', '×', host.close)]:
            btn = QPushButton(glyph)
            btn.setObjectName('moon'+name)
            btn.setAccessibleName(name)
            btn.setToolTip(name)
            btn.setFixedSize(30, 30)
            btn.clicked.connect(action)
            row.addWidget(btn)
            if name == 'Maximise':
                self.max_button = btn
        host.installEventFilter(self)

    def toggle(self):
        if self.host.isMaximized():
            self.host.showNormal()
        else:
            self.host.showMaximized()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.WindowStateChange:
            large = self.host.isMaximized()
            label = 'Restore' if large else 'Maximise'
            self.max_button.setText('❐' if large else '□')
            self.max_button.setAccessibleName(label)
            self.max_button.setToolTip(label)
        return False

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.host.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle()


class MoonFrame(QWidget):
    def __init__(self, host, content):
        super().__init__(host)
        self.host = host
        host.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setMouseTracking(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(0)
        layout.addWidget(MoonTitle(host))
        layout.addWidget(content, 1)

    def edges(self, point):
        if self.host.isMaximized():
            return None
        e = Qt.Edge
        x = e.LeftEdge if point.x()<5 else e.RightEdge if point.x()>=self.width()-5 else None
        y = e.TopEdge if point.y()<5 else e.BottomEdge if point.y()>=self.height()-5 else None
        return x|y if x and y else x or y

    def mouseMoveEvent(self, event):
        edge = self.edges(event.pos())
        c, e = Qt.CursorShape, Qt.Edge
        if edge in (e.LeftEdge,e.RightEdge):
            self.setCursor(c.SizeHorCursor)
        elif edge in (e.TopEdge,e.BottomEdge):
            self.setCursor(c.SizeVerCursor)
        elif edge:
            self.setCursor(c.SizeFDiagCursor if edge in (e.TopEdge|e.LeftEdge,e.BottomEdge|e.RightEdge) else c.SizeBDiagCursor)
        else:
            self.unsetCursor()

    def leaveEvent(self, event):
        self.unsetCursor()

    def mousePressEvent(self, event):
        edge = self.edges(event.pos())
        if edge and event.button()==Qt.MouseButton.LeftButton:
            self.host.windowHandle().startSystemResize(edge)

class Window(QMainWindow):
    def __init__(self):
        super().__init__();self.setWindowTitle('PULSE • Apex');self.resize(1000,700);self.setMinimumSize(720,500);self.latest=None
        root=QWidget();self.setCentralWidget(MoonFrame(self,root));layout=QHBoxLayout(root);layout.setContentsMargins(18,18,18,18);layout.setSpacing(18)
        nav=QVBoxLayout();layout.addLayout(nav);brand=QLabel('P U L S E');brand.setObjectName('brand');nav.addWidget(brand);nav.addWidget(QLabel('HEXANE DYNAMICS'));self.stack=QStackedWidget();layout.addWidget(self.stack,1);self.buttons=[];self.pages=[]
        for i,name in enumerate(['Overview','Hardware','Processes','Power','Storage','Network','Settings']):
            b=QPushButton(name);b.setCheckable(True);b.clicked.connect(lambda _,j=i:self.select(j));nav.addWidget(b);self.buttons.append(b)
            scroll=QScrollArea();scroll.setWidgetResizable(True);page=QWidget();v=QVBoxLayout(page);v.setSpacing(12);title=QLabel(name);title.setObjectName('heading');v.addWidget(title);scroll.setWidget(page);self.stack.addWidget(scroll);self.pages.append(v)
        nav.addStretch();nav.addWidget(QLabel('v1.0 RC3 • APEX'));self.cards={};self.gauges={};grid=QGridLayout();self.pages[0].addLayout(grid)
        for i,(key,name) in enumerate([('cpu','PROCESSOR'),('gpu','INTEL GRAPHICS'),('ram','MEMORY'),('bat','BATTERY')]):
            card=QWidget();card.setObjectName('panel');v=QVBoxLayout(card);v.addWidget(QLabel(name));val=QLabel('—');val.setObjectName('metric');line=QHBoxLayout();g=Gauge({'cpu':'#83cfff','gpu':'#b4a0ed','ram':'#9ed7bc','bat':'#e5c38a'}[key]);self.gauges[key]=g;line.addWidget(g);line.addWidget(val,1);v.addLayout(line);sub=QLabel('Waiting for telemetry');sub.setWordWrap(True);v.addWidget(sub);self.cards[key]=(val,sub);grid.addWidget(card,i//2,i%2)
        self.pages[0].addWidget(QLabel('ACTIVITY • Last 60 samples   |   CPU blue · RAM green · GPU purple'));self.graph=Graph();self.pages[0].addWidget(self.graph);self.pages[0].addStretch()
        self.corebars=[];coregrid=QGridLayout();self.pages[1].addLayout(coregrid)
        for i in range(p.cpu_count() or 1):
            panel=QWidget();panel.setObjectName('panel');cv=QVBoxLayout(panel);cv.addWidget(QLabel(f'LOGICAL CPU {i}'));bar=QProgressBar();bar.setRange(0,100);cv.addWidget(bar);self.corebars.append(bar);coregrid.addWidget(panel,i//2,i%2)
        self.gpu_detail=QLabel('GPU telemetry waiting');self.gpu_detail.setWordWrap(True);self.pages[1].addWidget(self.gpu_detail)
        self.gpu_graphs={}
        for name in ('Render/3D','Blitter','Video','VideoEnhance'):
            label=QLabel(name);graph=Graph();graph.setMinimumHeight(80);self.pages[1].addWidget(label);self.pages[1].addWidget(graph);self.gpu_graphs[name]=(label,graph)
        self.hardware=QLabel();self.hardware.setWordWrap(True);self.pages[1].addWidget(self.hardware);self.pages[1].addStretch()
        self.search=QLineEdit();self.search.setPlaceholderText('Search process name or PID');self.pages[2].addWidget(self.search);self.search.textChanged.connect(self.update_processes);self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(['PID','Process','CPU %','RAM MiB']);self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch);self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers);self.pages[2].addWidget(self.table,1)
        self.power=QLabel();self.pages[3].addWidget(self.power);self.pages[3].addStretch();self.storage_ring=Gauge('#83cfff');self.storage_capacity=QLabel('Waiting for storage');self.storage_capacity.setObjectName('metric');diskcard=QWidget();diskcard.setObjectName('panel');dl=QHBoxLayout(diskcard);dl.addWidget(self.storage_ring);dl.addWidget(self.storage_capacity,1);self.pages[4].addWidget(diskcard);self.diskgraph=Graph();self.pages[4].addWidget(QLabel('DISK ACTIVITY · read blue / write green · adaptive scale'));self.pages[4].addWidget(self.diskgraph);self.storage=QLabel();self.storage.setWordWrap(True);self.pages[4].addWidget(self.storage);self.pages[4].addStretch();self.netgraph=Graph();self.pages[5].addWidget(QLabel('TRAFFIC · download blue / upload green · adaptive scale'));self.pages[5].addWidget(self.netgraph);self.network=QLabel();self.pages[5].addWidget(self.network);self.pages[5].addStretch()
        for label in (self.hardware,self.power,self.storage,self.network):label.setObjectName('detail');label.setTextFormat(Qt.TextFormat.PlainText)
        self.settings=QSettings('Hexane Dynamics','Pulse');self.quitting=False;self.last_alert={};self.profile_job=None
        self.tray=QSystemTrayIcon(QIcon(str(Path(__file__).with_name("pulse.svg"))),self);self.setWindowIcon(self.tray.icon());menu=QMenu(self);menu.addAction('Open Pulse',self.restore);menu.addAction('Quit Pulse',self.quit_app);self.tray.setContextMenu(menu);self.tray.activated.connect(lambda reason:self.restore() if reason==QSystemTrayIcon.ActivationReason.Trigger else None)
        if QSystemTrayIcon.isSystemTrayAvailable():self.tray.show()
        self.profile=QComboBox();self.profile.addItems(['power-saver','balanced','performance']);self.profile_status=QLabel('Checking system power profiles');self.profile_apply=QPushButton('Apply selected profile');self.profile_apply.clicked.connect(self.apply_profile);self.profile.hide();self.profile_apply.hide();self.profile_buttons={};profiles=QHBoxLayout()
        for key,title,desc in [('power-saver','♧  Efficiency','Extend battery life'),('balanced','◈  Balanced','Everyday performance'),('performance','ϟ  Performance','Maximum responsiveness')]:
            button=QPushButton(title+'\n\n'+desc);button.setObjectName('profileCard');button.setCheckable(True);button.setEnabled(False);button.clicked.connect(lambda _,k=key:self.choose_profile(k));profiles.addWidget(button,1);self.profile_buttons[key]=button
        self.pages[3].insertLayout(1,profiles);self.pages[3].insertWidget(2,self.profile_status)
        self.profile_apply.setEnabled(False);self.profile.setEnabled(False);self.profile_job=ProfileJob();self.profile_job.result.connect(self.profile_result);self.profile_job.start()
        self.hide_on_close=QCheckBox('Keep running in system tray when closed');self.hide_on_close.setChecked(self.settings.value('tray',False,type=bool));self.pages[6].addWidget(self.hide_on_close)
        self.alerts=QCheckBox('Enable temperature and low battery alerts');self.alerts.setChecked(self.settings.value('alerts',False,type=bool));self.pages[6].addWidget(self.alerts)
        self.temp_limit=QSpinBox();self.temp_limit.setRange(60,100);self.temp_limit.setSuffix(' °C');self.temp_limit.setValue(self.settings.value('temp',85,type=int));self.pages[6].addWidget(QLabel('CPU temperature warning'));self.pages[6].addWidget(self.temp_limit)
        self.bat_limit=QSpinBox();self.bat_limit.setRange(5,50);self.bat_limit.setSuffix('%');self.bat_limit.setValue(self.settings.value('battery',15,type=int));self.pages[6].addWidget(QLabel('Low battery warning'));self.pages[6].addWidget(self.bat_limit)
        self.export_enabled=QCheckBox('Publish local telemetry JSON (no network access)');self.export_enabled.setChecked(self.settings.value('export',False,type=bool));self.pages[6].addWidget(self.export_enabled)
        for control,signal in [(self.hide_on_close,self.hide_on_close.toggled),(self.alerts,self.alerts.toggled),(self.temp_limit,self.temp_limit.valueChanged),(self.bat_limit,self.bat_limit.valueChanged),(self.export_enabled,self.export_enabled.toggled)]:signal.connect(self.save_settings)
        export=QPushButton('Export current telemetry to CSV');export.clicked.connect(self.export_csv);self.pages[6].addWidget(export);self.pages[6].addStretch()
        self.table.verticalHeader().hide();self.table.setAlternatingRowColors(True);self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows);self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection);self.sort=QComboBox();self.sort.addItems(['CPU usage','Memory usage','Process name','PID']);self.sort.currentIndexChanged.connect(self.update_processes);self.pages[2].insertWidget(2,self.sort)
        self.select(0);self.worker=Sampler();self.worker.sample.connect(self.update_data);self.worker.start()
    def select(self,i):
        self.stack.setCurrentIndex(i)
        for j,b in enumerate(self.buttons):b.setChecked(i==j)
    def update_processes(self,*_):
        if not self.latest:return
        query=self.search.text().lower();rows=[r for r in self.latest['rows'] if query in r[1].lower() or query in str(r[0])];mode=self.sort.currentIndex();rows.sort(key=lambda r: (r[2],r[3],r[1].lower(),r[0])[mode],reverse=mode<2);self.table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,value in enumerate((str(r[0]),r[1],f'{r[2]:.1f}',f'{r[3]/1048576:.1f}')):self.table.setItem(i,j,QTableWidgetItem(value))
    def update_data(self,s):
        old=self.latest;self.latest=s;r=s['ram'];b=s['bat'];f=s['freq'];rates=s['rates'];values={'cpu':(fmt(s['cpu'],'%'),fmt(f.current/1000 if f else None,' GHz',2)+' · '+fmt(s['temp'],' °C')),'gpu':(fmt(s['gpu'],'%'),fmt(s['gf'],' MHz',0)),'ram':(size(r.total-r.available),f'{size(r.available)} available / {size(r.total)} total'),'bat':(fmt(b.percent if b else None,'%',0),('Plugged in' if b.power_plugged else 'On battery') if b else 'No battery telemetry')}
        extra=s['gpu_extra'];engines=extra.get('engines',{})
        self.gpu_detail.setText('INTEL GPU · '+('Live engine telemetry' if extra else 'Helper offline / waiting')+'\nGPU power: '+fmt(extra.get('watts'),' W',3)+' · Idle residency: '+fmt(extra.get('rc6'),'%'))
        for name,(label,graph) in self.gpu_graphs.items():
            v=engines.get(name);label.setText(name+' · '+fmt(v,'%'));graph.add(v)
        if extra:values['gpu']=(fmt(s['gpu'],'%'),fmt(s['gf'],' MHz',0)+' · Render/3D')
        for k,(v,sub) in values.items():self.cards[k][0].setText(v);self.cards[k][1].setText(sub)
        for key,v in [('cpu',s['cpu']),('gpu',s['gpu']),('ram',r.percent),('bat',b.percent if b else None)]:self.gauges[key].setValue(v)
        for bar,v in zip(self.corebars,s['cores']):bar.setValue(round(v))
        rootpart=next((u for dev,mount,fs,u in s['parts'] if mount=='/'),None)
        if rootpart:self.storage_ring.setValue(rootpart.percent);self.storage_capacity.setText(size(rootpart.free)+' free')
        self.diskgraph.add_rates(*rates[:2]);self.netgraph.add_rates(*rates[2:]);self.graph.add(s['cpu'],r.percent,s['gpu']);self.hardware.setText('TEMPERATURE SENSORS\n'+('\n'.join(f'{n} / {l}: {v:.1f} °C' for n,l,v in s['temps']) or 'Unavailable')+'\n\nSWAP\n'+size(s['swap'].used)+' / '+size(s['swap'].total))
        self.power.setText('Battery charge: '+values['bat'][0]+'\nStatus: '+values['bat'][1]+'\nBattery health: '+fmt(s['health'],'%')+'\nBattery power: '+fmt(s['watts'],' W'))
        self.storage.setText('READ   '+size(rates[0])+'/s\nWRITE  '+size(rates[1])+'/s\n\n'+ '\n\n'.join(f'{dev} · {mount} ({fs})\n{size(u.used)} used / {size(u.total)} · {u.percent}%\n{size(u.free)} free' for dev,mount,fs,u in s['parts'])+'\n\nDRIVE HEALTH\n'+s['smart'])
        n=s['net'];self.network.setText('DOWNLOAD   '+size(rates[2])+'/s\nUPLOAD     '+size(rates[3])+'/s\n\n'+(f'Total received: {size(n.bytes_recv)}\nTotal sent: {size(n.bytes_sent)}' if n else 'Counters unavailable')+'\n\nTotals include all interfaces.')
        if old is None or old['rows'] is not s['rows']:self.update_processes()
        self.tray.setToolTip(f"Pulse | CPU {s['cpu']:.0f}% | RAM {r.percent:.0f}%")
        if self.alerts.isChecked():
            for key,condition,message in [('temperature',s['temp'] is not None and s['temp']>=self.temp_limit.value(),'CPU temperature is above your warning threshold'),('battery',b is not None and not b.power_plugged and b.percent<=self.bat_limit.value(),'Battery is below your warning threshold')]:
                if condition and time.monotonic()-self.last_alert.get(key,-10000)>300:
                    self.last_alert[key]=time.monotonic();self.tray.showMessage('Pulse warning',message,QSystemTrayIcon.MessageIcon.Warning,5000)
        if self.export_enabled.isChecked():
            try:
                path=self.telemetry_path();path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:json.dump(self.snapshot(),f);tmp=f.name
                os.replace(tmp,path)
            except OSError:pass
    def telemetry_path(self):return Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))/'telemetry.json'
    def snapshot(self):
        s=self.latest;b=s['bat'];return dict(timestamp=time.time(),cpu_percent=s['cpu'],ram_percent=s['ram'].percent,gpu_percent=s['gpu'],gpu_power_w=s['gpu_extra'].get('watts'),gpu_idle_percent=s['gpu_extra'].get('rc6'),cpu_temp_c=s['temp'],battery_percent=b.percent if b else None,battery_watts=s['watts'],disk_read_bps=s['rates'][0],disk_write_bps=s['rates'][1],network_rx_bps=s['rates'][2],network_tx_bps=s['rates'][3])
    def save_settings(self,*_):
        for k,v in [('tray',self.hide_on_close.isChecked()),('alerts',self.alerts.isChecked()),('temp',self.temp_limit.value()),('battery',self.bat_limit.value()),('export',self.export_enabled.isChecked())]:self.settings.setValue(k,v)
        if not self.export_enabled.isChecked():
            try:self.telemetry_path().unlink(missing_ok=True)
            except OSError:pass
    def export_csv(self):
        if not self.latest:return
        path,_=QFileDialog.getSaveFileName(self,'Export telemetry','pulse.csv','CSV (*.csv)')
        if path:
            try:
                row=self.snapshot()
                with open(path,'w',newline='') as f:w=csv.DictWriter(f,fieldnames=row.keys());w.writeheader();w.writerow(row)
            except OSError as e:QMessageBox.warning(self,'Export failed',str(e))
    def choose_profile(self,key):
        if self.profile_job.isRunning():return
        self.profile.setCurrentText(key);self.apply_profile()
        for button in self.profile_buttons.values():button.setEnabled(False)
    def profile_result(self,profiles,current,message):
        for key,button in self.profile_buttons.items():button.setEnabled(key in profiles);button.setChecked(key==current)
        self.profile.clear();self.profile.addItems(profiles);self.profile.setCurrentText(current);self.profile_status.setText(message);self.profile.setEnabled(bool(profiles));self.profile_apply.setEnabled(bool(profiles))
    def apply_profile(self):
        if self.profile_job.isRunning():return
        self.profile_apply.setEnabled(False);self.profile_job=ProfileJob(self.profile.currentText());self.profile_job.result.connect(self.profile_result);self.profile_job.start()
    def restore(self):self.showNormal();self.raise_();self.activateWindow()
    def quit_app(self):self.quitting=True;self.close()
    def closeEvent(self,e):
        if not self.quitting and self.hide_on_close.isChecked() and self.tray.isVisible():self.hide();e.ignore();return
        self.worker.requestInterruption();self.worker.wait();self.profile_job.wait();self.tray.hide();e.accept();QApplication.instance().quit()

class ProfileJob(QThread):
    result=Signal(object,str,str)
    def __init__(self,target=None):super().__init__();self.target=target
    def run(self):
        try:
            def call(*args):return subprocess.run(['powerprofilesctl',*args],capture_output=True,text=True,timeout=8,check=True).stdout
            import re
            profiles=re.findall(r'^\s*\*?\s*(power-saver|balanced|performance):',call('list'),re.M)
            message='Active system power profile'
            if self.target in profiles:
                try:call('set',self.target)
                except (OSError,subprocess.SubprocessError):message='Profile change denied or unavailable'
            current=call('get').strip();self.result.emit(profiles,current,message+': '+current)
        except (OSError,subprocess.SubprocessError):self.result.emit([], '', 'System power profiles unavailable (powerprofilesctl required)')

def main():
    app=QApplication(sys.argv);app.setApplicationName('Pulse');app.setDesktopFileName('com.hexane.Pulse');app.setWindowIcon(QIcon(str(Path(__file__).with_name('pulse.svg'))));app.setOrganizationName('Hexane Dynamics');lock=QLockFile(str(Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.RuntimeLocation) or tempfile.gettempdir())/f'hexane-pulse-{os.getuid()}.lock'));
    if not lock.tryLock(100):return
    app.setStyle('Fusion');app.setStyleSheet('''QWidget{background:#121318;color:#F0F2F5;font-size:14px} QLabel{background:transparent} QLabel#brand{font-size:25px;font-weight:800;color:#C4CFE5} QLabel#heading{font-size:30px;font-weight:700} QLabel#metric{font-size:32px;font-weight:700;color:#C4CFE5} QLabel#detail{background:#1B1E26;padding:18px;border-radius:14px;font-size:16px} QWidget#panel{background:#1B1E26;border-radius:14px} QPushButton{background:#252832;border:0;border-radius:9px;padding:13px;text-align:left;min-width:115px} QPushButton:checked{background:#343844;color:#C4CFE5} QLineEdit,QTableWidget{background:#1B1E26;border:1px solid #343844;border-radius:8px;padding:8px} QHeaderView::section{background:#252832;color:#ddd;padding:8px;border:0} QScrollArea{border:0} QPushButton:hover{background:#404655} QPushButton#profileCard{min-width:0;min-height:100px;text-align:center;font-weight:600} QPushButton:disabled{color:#60656c} QProgressBar{background:#343844;border:0;border-radius:6px;text-align:center;min-height:16px} QProgressBar::chunk{background:#596783;border-radius:6px} QComboBox,QSpinBox{background:#252832;border:1px solid #343844;border-radius:8px;padding:9px} QCheckBox{spacing:12px;padding:10px} QCheckBox::indicator{width:34px;height:18px;border-radius:9px;background:#444953} QCheckBox::indicator:checked{background:#C4CFE5;border:2px solid #596783} QTableWidget{alternate-background-color:#202329} QPushButton:checked {background:#C4CFE5;color:#121318} QPushButton:checked:hover {background:#E1E8F6} QProgressBar {color:#F0F2F5}
    QWidget#moonHeader {background:#1B1E26;border-bottom:1px solid #343844}
    QWidget#moonHeader QLabel {font-size:14px;font-weight:700}
    QWidget#moonHeader QPushButton {background:#343844;color:#F0F2F5;min-width:0;padding:0;text-align:center;font-size:17px;font-weight:600;border-radius:9px}
    QWidget#moonHeader QPushButton:hover {background:#505666}
    QWidget#moonHeader QPushButton:pressed {background:#424959}
    QWidget#moonHeader QPushButton#moonClose:hover {background:#94364A}
    QWidget#moonHeader QPushButton:focus {border:1px solid #C4CFE5}
    ''');w=Window();w.show();sys.exit(app.exec())
if __name__=='__main__':main()
