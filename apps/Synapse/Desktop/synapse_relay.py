"""Synapse Relay. GNOME owns the virtual output and RDP session."""
import os, subprocess, time
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication,QLabel,QPushButton,QHBoxLayout,QVBoxLayout,QFrame

SCHEMA='org.gnome.desktop.remote-desktop.rdp'
KEY='screen-share-mode'
MARK=Path.home()/'.local/state/synapse-relay/previous'
def call(*args):
    return subprocess.run(args,timeout=3,check=True,capture_output=True,text=True).stdout.strip()
def get(key=KEY):
    return call('/usr/bin/gsettings','get',SCHEMA,key)
def put(value):
    call('/usr/bin/gsettings','set',SCHEMA,KEY,value)
    if get()!=value:raise ValueError('Zorin did not apply the display mode.')
def restore():
    if MARK.exists():
        value=MARK.read_text().strip()
        if value not in ("'mirror-primary'","'extend'"):raise ValueError('Unknown saved display mode.')
        if get()=="'extend'" and value!="'extend'":put(value)
        MARK.unlink()
def busy():
    return bool(call('ss','-Hnt','state','established','sport = :3389'))
def validate():
    if os.environ.get('XDG_SESSION_TYPE')!='wayland' and not os.environ.get('WAYLAND_DISPLAY'):raise ValueError('Relay needs a Wayland session.')
    if get('enable')!='true' or not call('ss','-Hlnt','sport = :3389'):
        raise ValueError('Enable Desktop Sharing on port 3389 as for Neural Control.')
    if busy():raise ValueError('Close Neural Control and other RDP sessions first.')
    old=get()
    if old not in ("'mirror-primary'","'extend'"):raise ValueError('Unsupported RDP configuration.')
    if 'extend' not in call('/usr/bin/gsettings','range',SCHEMA,KEY):raise ValueError('GNOME does not support Extend here.')
    return old
class Relay:
    def __init__(self,window,layout):
        self.window=window
        self.engine=None
        self.connected=False
        self.deadline=0
        card=QFrame();card.setObjectName('panel');layout.addWidget(card)
        box=QVBoxLayout(card);box.setContentsMargins(20,16,20,16);box.setSpacing(10)
        title=QLabel('RELAY    /    Wireless display')
        title.setStyleSheet('font-weight:bold;color:#b4dcff;font-size:16px')
        box.addWidget(title)
        self.info=QLabel('Extend this desktop onto your phone. Temporarily changes the mode for all new RDP connections.')
        self.info.setWordWrap(True);box.addWidget(self.info)
        row=QHBoxLayout();box.addLayout(row)
        self.start=QPushButton('Enable Relay');self.start.clicked.connect(self.toggle);row.addWidget(self.start)
        settings=QPushButton('Arrange displays')
        settings.clicked.connect(self.displays);row.addWidget(settings)
        self.timer=QTimer(window);self.timer.setInterval(1500);self.timer.timeout.connect(self.tick)
        QApplication.instance().aboutToQuit.connect(self.stop)
        if MARK.exists():self.stop()
    def displays(self):
        try:subprocess.Popen(['/usr/bin/gnome-control-center','display'])
        except OSError:self.info.setText('Open Settings → Displays to arrange the screens.')
    def toggle(self):
        if self.engine or MARK.exists():self.stop();return
        try:
            e=self.window.engine
            if not getattr(e,'client',None):raise ValueError('Connect your phone in Synapse first.')
            old=validate()
            MARK.parent.mkdir(parents=True,exist_ok=True)
            with MARK.open('x') as f:f.write(old)
            self.engine=e
            if old!="'extend'":put("'extend'")
            self.connected=False
            self.displays_before=len(QApplication.screens())
            self.deadline=time.monotonic()+126
            e.relay_until=self.deadline
            self.start.setText('Cancel')
            self.timer.start();self.tick()
        except Exception as ex:self.stop(str(ex))
    def tick(self):
        try:
            if get()!="'extend'":self.stop('Display mode changed externally.');return
            if busy():
                self.connected=True
                self.engine.relay_until=0
                self.start.setText('Restore mode')
                if len(QApplication.screens())>self.displays_before:
                    self.info.setText('Display added  ·  Drag a window across or use Super + Shift + Arrow. Back on the phone ends Relay.')
                else:
                    self.info.setText('RDP connected  ·  Waiting for another display. Check Arrange displays if the phone mirrors the laptop.')
            elif self.connected or time.monotonic()+6>=self.deadline or self.window.engine is not self.engine or not self.engine.client:
                self.stop()
            else:self.info.setText('Ready  ·  Open Control → Relay on your phone within %d seconds.'%max(0,int(self.deadline-6-time.monotonic())))
        except Exception as ex:self.stop(str(ex))
    def stop(self,message=''):
        self.timer.stop()
        if self.engine:self.engine.relay_until=0
        self.engine=None
        try:
            restore()
            self.start.setText('Enable Relay')
            self.info.setText(message or 'Previous mode restored. Close any live session on the phone.' )
        except Exception:
            self.info.setText('Could not restore your RDP display mode. Retry here.')
            self.start.setText('Retry restore')
