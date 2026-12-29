from PySide6.QtWidgets import QSlider,QHBoxLayout
from PySide6.QtCore import Qt
import sys,socket,subprocess,html,shutil
from pathlib import Path
from PySide6.QtGui import QIcon,QPainter,QPen,QColor
from PySide6.QtWidgets import QFrame,QHBoxLayout,QApplication,QWidget,QVBoxLayout,QLabel,QLineEdit,QPushButton,QFileDialog,QMessageBox,QScrollArea
from PySide6.QtCore import Signal,Qt,QTimer,QRectF,QPointF
import time, math, threading, json
from engine import Engine
from media_link import MediaLink
from PySide6.QtWidgets import QSystemTrayIcon,QMenu
from PySide6.QtNetwork import QLocalServer,QLocalSocket

class MotionButton(QPushButton):
    def __init__(self, text):
        super().__init__(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(44)

class NeuralDiagram(QWidget):
    def __init__(self,status):
        super().__init__(); self.status=status; self.setMinimumHeight(100); self.online=False
        self.timer=QTimer(self); self.timer.timeout.connect(self.update)
    def showEvent(self,event): self.timer.start(33); super().showEvent(event)
    def hideEvent(self,event): self.timer.stop(); super().hideEvent(event)
    def paintEvent(self,event):
        s=self.status.text().lower()
        if s.startswith(('phone connected','connected')): self.online=True
        elif s.startswith(('waiting','disconnected')): self.online=False
        direction=1 if s.startswith('sending ') else -1 if s.startswith('receiving ') else 0
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing); scale=min(self.width()/320,self.height()/100); p.translate((self.width()-320*scale)/2,(self.height()-100*scale)/2); p.scale(scale,scale)
        ink=QColor('#83cfff' if self.online else '#777777'); p.setPen(QPen(ink,1.6)); p.setBrush(QColor('#181818')); p.drawRoundedRect(QRectF(30,5,43,76),8,8); p.drawRoundedRect(QRectF(231,19,75,49),4,4); p.drawLine(QPointF(224,73),QPointF(313,73)); p.drawLine(QPointF(231,78),QPointF(306,78)); p.setPen(QPen(QColor('#343434'),1.5)); p.drawLine(QPointF(81,43),QPointF(222,43)); p.setPen(QPen(ink,1.6)); p.setBrush(QColor('#222222')); p.drawEllipse(QPointF(160,43),20,20); p.drawLine(QPointF(150,39),QPointF(170,39)); p.drawLine(QPointF(170,39),QPointF(165,34)); p.drawLine(QPointF(170,48),QPointF(150,48)); p.drawLine(QPointF(150,48),QPointF(155,53));
        if self.online:
            for i in range(6):
                phase=(time.monotonic()/(1.1 if direction else 2.4)+i/6)%1; x=88+i*25 if not direction else 88+(phase if direction<0 else 1-phase)*128
                if abs(x-160)<24: continue
                col=QColor('#83cfff'); col.setAlpha(230 if direction else int(75+180*(.5+.5*math.sin(phase*math.tau)))); p.setPen(Qt.PenStyle.NoPen); p.setBrush(col); p.drawEllipse(QPointF(x,43),2.5,2.5)
        p.setPen(ink); p.drawText(QRectF(0,82,104,16),Qt.AlignmentFlag.AlignCenter,'Phone'); p.drawText(QRectF(216,82,104,16),Qt.AlignmentFlag.AlignCenter,'Laptop'); p.end()

class Synapse(QWidget):
    update=Signal(str)
    offer=Signal(object)
    clipboard_in=Signal(str)
    notification_in=Signal(str)
    def __init__(self):
        super().__init__(); self.engine=None; self.setWindowTitle('Synapse — QuickDrop'); self.resize(720,680)
        self.setStyleSheet('QWidget {background:#000000;color:#f5f5f5;font-family:sans-serif;} QLineEdit,QPushButton {background:#151515;border:1px solid #292929;border-radius:20px;padding:12px;} QPushButton:hover {background:#353535;border:1px solid #83cfff;} QPushButton:pressed {background:#353535;border:1px solid #c4deff;padding-top:14px;padding-bottom:10px;} QPushButton:focus {border:2px solid #83cfff;} QPushButton:disabled {background:#191919;color:#8194aa;border:1px solid #40536b;} QLabel {background:transparent;} QFrame#panel {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #151515,stop:1 #151515);border:1px solid #292929;border-radius:22px;} QFrame#panel QWidget {background:transparent;} QFrame#panel QPushButton {background:#282828;} QFrame#panel QPushButton:hover {background:#353535;} QFrame#panel QPushButton:pressed {background:#353535;} QFrame#panel QLineEdit {background:#0b1927;}')
        outer=QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        scroll=QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet('QScrollArea {border:none;} QScrollBar:vertical {background:#000000;width:8px;margin:4px 0;} QScrollBar::handle:vertical {background:#292929;border-radius:4px;min-height:32px;} QScrollBar::handle:vertical:hover {background:#83cfff;} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px;} QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}')
        content=QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        v=QVBoxLayout(content)
        v.setContentsMargins(24,24,24,24)
        v.setSpacing(12)
        for t,size in [('HEXANE DYNAMICS  /  ECOSYSTEM',12),('S Y N A P S E',32),('Your devices. One workspace.',17)]:
            l=QLabel(t); l.setStyleSheet(f'font-size:{size}px'); v.addWidget(l)
        panel=QFrame(); panel.setObjectName('panel'); v.addWidget(panel); p=QVBoxLayout(panel); p.setContentsMargins(22,18,22,18); p.setSpacing(10)
        label=QLabel('YOUR ECOSYSTEM'); label.setStyleSheet('color:#83cfff;font-weight:bold;letter-spacing:2px'); p.addWidget(label)
        self.ip=QLineEdit(); self.ip.setPlaceholderText('Laptop IPv4 address'); p.addWidget(self.ip)
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s: s.connect(('192.0.2.1',9)); self.ip.setText(s.getsockname()[0])
        except OSError: pass
        self.start=MotionButton('Start pairing'); self.start.clicked.connect(self.begin); p.addWidget(self.start)
        self.details=QLineEdit(); self.details.setReadOnly(True); self.details.setEchoMode(QLineEdit.EchoMode.Password); self.details.setPlaceholderText('Pairing details appear here'); p.addWidget(self.details)
        copy=MotionButton('Copy pairing details'); copy.clicked.connect(lambda: QApplication.clipboard().setText(self.details.text())); p.addWidget(copy)
        stop=MotionButton('Disconnect / revoke pairing'); stop.clicked.connect(self.revoke); p.addWidget(stop)
        self.status=QLabel('Disconnected'); self.status.setWordWrap(True); p.addWidget(self.status); self.update.connect(self.transfer_update); self.offer.connect(self.ask_offer); p.insertWidget(1,NeuralDiagram(self.status))
        from synapse_relay import Relay
        self.relay_panel=Relay(self,v)
        quick=QFrame(); quick.setObjectName('panel'); v.addWidget(quick); q=QVBoxLayout(quick); q.setContentsMargins(22,18,22,18); q.addWidget(QLabel('QUICKDROP  /  Share anything.')); send=MotionButton('QuickDrop • Send files'); send.clicked.connect(self.pick); q.addWidget(send); cancel=MotionButton('Cancel active transfer'); cancel.clicked.connect(lambda: self.engine and self.engine.cancel()); q.addWidget(cancel); history=MotionButton('Transfer history'); history.clicked.connect(self.history); q.addWidget(history); self.setAcceptDrops(True); q.addWidget(QLabel('Drop files here • Received: ~/Documents/Synapse/Received')); clip=QFrame(); clip.setObjectName('panel'); v.addWidget(clip)
        c=QVBoxLayout(clip)
        c.setContentsMargins(22,18,22,18)
        c.setSpacing(10)
        c.addWidget(QLabel('UNIVERSAL CLIPBOARD'))
        c.addWidget(QLabel('Share copied text securely.'))

        self.incoming_clipboard=None
        self.clipboard_status=QLabel('No incoming text')
        self.clipboard_status.setWordWrap(True)
        c.addWidget(self.clipboard_status)
        self.clipboard_in.connect(self.receive_clipboard)

        for label,callback in [
            ('Send clipboard to phone',self.send_clipboard),
            ('Copy received text',self.copy_clipboard),
            ('Discard pending text',self.discard_clipboard)
        ]:
            button=MotionButton(label)
            button.clicked.connect(callback)
            c.addWidget(button)

        notices=QFrame()
        notices.setObjectName('panel')
        v.addWidget(notices)
        n=QVBoxLayout(notices)
        n.setContentsMargins(22,18,22,18)
        n.setSpacing(10)

        n.addWidget(QLabel('NEURAL NOTIFICATIONS'))

        description=QLabel(
            'App arrival alerts only. Message contents remain on your phone.')
        description.setWordWrap(True)
        n.addWidget(description)

        from PySide6.QtWidgets import QCheckBox

        self.notification_toggle=QCheckBox('Show phone notifications')
        self.notification_toggle.setChecked(False)
        n.addWidget(self.notification_toggle)

        self.notification_status=QLabel(
            'Enable here and select apps on your phone.')
        self.notification_status.setWordWrap(True)
        n.addWidget(self.notification_status)

        self.notification_in.connect(self.show_phone_notification)


        phone=QFrame()
        phone.setObjectName("panel")
        v.addWidget(phone)

        pm=QVBoxLayout(phone)
        pm.setContentsMargins(22,18,22,18)
        pm.setSpacing(10)

        pm.addWidget(QLabel("MEDIA LINK • PHONE"))

        self.phone_art=QLabel("♫")
        self.phone_art.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.phone_art.setMinimumHeight(192)
        self.phone_art.setStyleSheet("background:#242424;border-radius:20px;font-size:48px;")
        pm.addWidget(self.phone_art)
        self.last_art=None
        self.phone_title=QLabel("No available phone player")
        self.phone_title.setTextFormat(Qt.TextFormat.PlainText)
        self.phone_title.setWordWrap(True)
        self.phone_title.setStyleSheet(
            "font-size:20px;font-weight:bold;")
        pm.addWidget(self.phone_title)

        self.phone_artist=QLabel("")
        self.phone_artist.setTextFormat(Qt.TextFormat.PlainText)
        self.phone_artist.setWordWrap(True)
        pm.addWidget(self.phone_artist)

        self.phone_seek=QSlider(Qt.Orientation.Horizontal)
        self.phone_seek.setRange(0,1000)
        self.phone_seek.sliderReleased.connect(
            self.seek_phone_media)
        pm.addWidget(self.phone_seek)

        self.phone_time=QLabel("—")
        pm.addWidget(self.phone_time)

        controls=QHBoxLayout()
        self.phone_previous=MotionButton("Previous")
        self.phone_play=MotionButton("Play")
        self.phone_next=MotionButton("Next")

        self.phone_previous.clicked.connect(
            lambda: self.phone_media_command("previous"))
        self.phone_next.clicked.connect(
            lambda: self.phone_media_command("next"))
        self.phone_play.clicked.connect(
            self.toggle_phone_media)

        for button in (self.phone_previous,
                       self.phone_play,self.phone_next):
            controls.addWidget(button)

        pm.addLayout(controls)

        self.phone_snapshot={}
        self.phone_media_timer=QTimer(self)
        self.phone_media_timer.timeout.connect(
            self.refresh_phone_media)
        self.phone_media_timer.start(1000)
        self.refresh_phone_media()

        v.addStretch()
        v.addWidget(QLabel('v0.9.2 • Obsidian')); self.enabled=True; self.timer=QTimer(self); self.timer.timeout.connect(self.network_check); self.timer.start(4000); QTimer.singleShot(0,self.network_check)

    def refresh_phone_media(self):
        import time

        state={}
        if self.engine and self.engine.client:
            with self.engine.phone_media_lock:
                if time.monotonic()-self.engine.phone_media_updated<10:
                    state=dict(self.engine.phone_media_state)

        art=state.get("art","")
        if art!=self.last_art:
            self.last_art=art
            self.phone_art.setText("♫")
            try:
                import base64
                from PySide6.QtGui import QPixmap,QImageReader
                from PySide6.QtCore import QBuffer,QByteArray,QIODevice
                if isinstance(art,str) and 0<len(art)<=24000:
                    buf=QBuffer();buf.setData(QByteArray(base64.b64decode(art,validate=True)));buf.open(QIODevice.OpenModeFlag.ReadOnly)
                    reader=QImageReader(buf);size=reader.size()
                    if 0<size.width()<=256 and 0<size.height()<=256:
                        image=reader.read()
                        if not image.isNull():self.phone_art.setPixmap(QPixmap.fromImage(image))
            except Exception:pass
        self.phone_snapshot=state
        available=state.get("available") is True

        self.phone_title.setText(
            str(state.get("title") or "Unknown track")[:240]
            if available else "No available phone player")

        self.phone_artist.setText(
            str(state.get("artist",""))[:160]
            if available else "Enable phone media access in Synapse.")

        playing=state.get("playing") is True
        self.phone_play.setText("Pause" if playing else "Play")

        self.phone_play.setEnabled(
            available and state.get(
                "pause" if playing else "play") is True)

        self.phone_previous.setEnabled(
            available and state.get("previous") is True)
        self.phone_next.setEnabled(
            available and state.get("next") is True)

        def number(key):
            value=state.get(key,0)
            return max(0,value) if type(value)==int else 0

        position=number("position")
        duration=number("duration")

        def clock(ms):
            seconds=ms//1000
            return f"{seconds//60}:{seconds%60:02d}"

        self.phone_time.setText(
            clock(position)+" / "+clock(duration)
            if available else "—")

        self.phone_seek.setEnabled(
            available and state.get("seek") is True
            and duration>0)

        if not self.phone_seek.isSliderDown():
            self.phone_seek.setValue(
                min(1000,position*1000//duration)
                if duration else 0)

    def phone_media_command(self,action,position=0):
        import time

        state=self.phone_snapshot
        engine=self.engine

        if not engine or not engine.client:
            return

        if state.get("available") is not True:
            return

        if state.get(action) is not True:
            return

        with engine.phone_media_lock:
            engine.phone_media_pending={
                "player":state.get("player"),
                "action":action,
                "position":position,
                "queued":time.monotonic()
            }

    def toggle_phone_media(self):
        self.phone_media_command(
            "pause" if self.phone_snapshot.get("playing")
            else "play")

    def seek_phone_media(self):
        duration=self.phone_snapshot.get("duration",0)
        if type(duration)==int and duration>0:
            self.phone_media_command(
                "seek",duration*self.phone_seek.value()//1000)

    def send_clipboard(self):
        if not self.engine or not self.engine.client:
            self.clipboard_status.setText("Connect your phone first")
            return

        engine=self.engine
        value=QApplication.clipboard().text()

        if not value or len(value.encode())>65536:
            self.clipboard_status.setText(
                "Text must be between 1 byte and 64 KiB")
            return

        answer=QMessageBox.question(
            self,
            "Send clipboard?",
            "Share copied text with your paired phone?",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)

        if answer!=QMessageBox.StandardButton.Yes:
            return

        if self.engine is engine and engine.client:
            engine.queue_clipboard(value)
            self.clipboard_status.setText(
                "Clipboard queued for phone")

    def receive_clipboard(self,value):
        if not self.engine:
            return

        self.incoming_clipboard=value
        self.clipboard_status.setText(
            "Text received • Ready to copy")

    def copy_clipboard(self):
        if self.incoming_clipboard is None:
            self.clipboard_status.setText("No incoming text")
            return

        selected=self.incoming_clipboard

        answer=QMessageBox.question(
            self,
            "Replace clipboard?",
            "Copy received text to this laptop?",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)

        if answer==QMessageBox.StandardButton.Yes:
            if self.incoming_clipboard is not selected:
                return

            QApplication.clipboard().setText(selected)
            self.incoming_clipboard=None
            self.clipboard_status.setText("Copied to laptop")

    def discard_clipboard(self):
        self.incoming_clipboard=None

        if self.engine:
            self.engine.discard_clipboard()

        self.clipboard_status.setText("No incoming text")

    def show_phone_notification(self,label):
        if not self.engine or not self.notification_toggle.isChecked():
            return

        executable=shutil.which("notify-send")

        if not executable:
            self.notification_status.setText(
                "Linux notification support unavailable")
            return

        label="".join(ch for ch in label if ch.isprintable())[:80]

        if not label:
            return

        try:
            subprocess.Popen([
                executable,
                "--app-name=Synapse",
                "--icon="+str(Path(__file__).with_name("interlock.svg")),
                "--urgency=normal",
                "--",
                "Synapse • Phone notification",
                html.escape(label)+" has a new notification"
            ],stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL)

            self.notification_status.setText(
                "Phone notification forwarded")

        except OSError:
            self.notification_status.setText(
                "Could not display notification")

    def transfer_update(self,message):
        self.status.setText(message)

        sent=message.startswith("Sent and verified: ")
        received=message.startswith("Received and verified: ")

        if not sent and not received:
            return

        executable=shutil.which("notify-send")
        if not executable:
            return

        filename=message.split(": ",1)[1]

        title=("QuickDrop • File sent" if sent
               else "QuickDrop • File received")

        body=html.escape(filename)+(
            "\nSHA-256 verified" if sent else
            "\nSaved to Documents/Synapse/Received"
        )

        icon=str(Path(__file__).with_name("interlock.svg"))

        try:
            subprocess.Popen([
                executable,
                "--app-name=Synapse",
                "--icon="+icon,
                "--hint=string:desktop-entry:com.hexane.synapse",
                "--urgency=normal",
                "--",
                title,body
            ],stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL)
        except OSError:
            pass

    def approve(self,name,size):
        event=threading.Event(); request=[name,size,event,False]; self.offer.emit(request); event.wait(60); return request[3]
    def ask_offer(self,request):
        if request[2].is_set(): return
        box=QMessageBox(self); box.setWindowTitle("Incoming file"); box.setTextFormat(Qt.TextFormat.PlainText); box.setText(f"Receive {request[0]} ({request[1]:,} bytes)?"); box.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No); box.setDefaultButton(QMessageBox.StandardButton.No); QTimer.singleShot(55000,box.reject); request[3]=box.exec()==QMessageBox.StandardButton.Yes; request[2].set()
    def history(self):
        p=Path.home()/".config/synapse/history.jsonl"
        rows=[json.loads(x)["message"] for x in p.read_text().splitlines()[-30:]] if p.exists() else []
        box=QMessageBox(self); box.setWindowTitle("Transfer history"); box.setTextFormat(Qt.TextFormat.PlainText); box.setText("\n".join(rows) or "No transfers yet")
        retry=box.addButton("Retry failed",QMessageBox.ButtonRole.ActionRole)
        box.addButton(QMessageBox.StandardButton.Close)
        box.exec()
        if box.clickedButton()==retry:
            self.retry_failed()
    def retry_failed(self):
        from PySide6.QtWidgets import QInputDialog
        entries=Engine.retry_entries()
        if not entries:
            QMessageBox.information(self,"Retry transfers","No failed outgoing transfers.")
            return
        path,ok=QInputDialog.getItem(
            self,"Retry transfers","Choose a file:",
            entries,0,False)
        if not ok:
            return
        if not self.engine:
            self.status.setText("Connect first")
            return
        if not Path(path).is_file():
            Engine.save_retry(path,False)
            self.status.setText("Retry failed: source file unavailable")
            return
        if path not in Engine.retry_entries():
            return
        self.engine.outgoing.put(path)
        self.status.setText("Retry queued: "+Path(path).name)

    def pick(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Send files'); self.enqueue(paths)
    def enqueue(self,paths):
        if not self.engine: self.status.setText('Connect first'); return
        for path in paths:
            if Path(path).is_file(): self.engine.outgoing.put(path)
    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls(): event.acceptProposedAction()
    def dropEvent(self,event):
        self.enqueue([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]); event.acceptProposedAction()
    def network_check(self):
        if not self.enabled: return
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s: s.connect(('192.0.2.1',9)); ip=s.getsockname()[0]
        except OSError: return
        if not self.engine or self.ip.text()!=ip:
            self.ip.setText(ip); self.begin()
    def begin(self):
        self.enabled=True
        self.end()
        e=None
        try:
            ip=self.ip.text().strip(); socket.inet_pton(socket.AF_INET,ip)
            if ip in ('0.0.0.0','127.0.0.1'): raise ValueError('Use your Wi-Fi IPv4 address')
            e=Engine(self.update.emit,self.approve,self.clipboard_in.emit,self.notification_in.emit,self.media); e.start(ip); self.engine=e; self.details.setText(f'{ip}:8765:{e.fingerprint}:{e.token}'); self.status.setText('Waiting for phone • Keep pairing details private'); self.start.setEnabled(False)
        except Exception as err:
            if e: e.close()
            self.status.setText(str(err))
    def revoke(self):
        self.enabled=False
        if self.engine: self.engine.revoke()
        else:
            e=Engine(self.update.emit,self.approve); e.revoke()
        self.end()
    def end(self):
        self.discard_clipboard()
        if self.engine: self.engine.close(); self.engine=None
        self.details.clear(); self.status.setText('Disconnected'); self.start.setEnabled(True)
    def set_media_enabled(self,enabled):
        self.media.enabled=bool(enabled)
        self.media_action.setChecked(bool(enabled))

    def setup_tray(self,icon):
        self.quitting=False
        self.tray=QSystemTrayIcon(icon,self)
        self.tray.setToolTip("Synapse • Personal Device Ecosystem")

        self.tray_menu=QMenu()
        self.media=MediaLink()
        self.media_action=self.tray_menu.addAction(
            "Allow phone media controls")
        self.media_action.setCheckable(True)
        self.media_action.setChecked(False)
        self.media_action.triggered.connect(
            self.set_media_enabled)
        self.tray_menu.addSeparator()

        self.tray_menu.addAction(
            "Open Synapse",self.open_dashboard)

        self.tray_menu.addAction(
            "Hide Synapse",self.hide)

        self.tray_menu.addSeparator()

        self.autostart_action=self.tray_menu.addAction(
            "Start at login")

        self.autostart_action.setCheckable(True)

        result=subprocess.run(
            ["systemctl","--user","is-enabled","synapse.service"],
            capture_output=True,text=True)

        self.autostart_action.setChecked(
            result.stdout.strip()=="enabled")

        self.autostart_action.triggered.connect(
            self.set_autostart)

        self.tray_menu.addSeparator()

        self.tray_menu.addAction(
            "Quit Synapse",self.quit_synapse)

        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self.tray_clicked)
        self.tray.show()

    def set_autostart(self,enabled):
        result=subprocess.run(
            ["systemctl","--user",
             "enable" if enabled else "disable",
             "synapse.service"],
            capture_output=True,text=True)

        if result.returncode!=0:
            self.autostart_action.setChecked(not enabled)
            QMessageBox.warning(
                self,"Synapse",
                "Could not change startup setting.")

    def open_dashboard(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def tray_clicked(self,reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick
        ):
            self.open_dashboard()

    def quit_synapse(self):
        self.quitting=True
        self.end()
        self.tray.hide()
        QApplication.instance().quit()

    def closeEvent(self,event):
        if getattr(self,"quitting",False):
            event.accept()
            return

        if QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()
            self.hide()
        else:
            event.ignore()
            self.showMinimized()

if __name__=='__main__':
    app=QApplication(sys.argv)
    app.setApplicationName("Synapse")
    app.setQuitOnLastWindowClosed(False)

    instance_name="hexane-synapse-desktop"
    existing=QLocalSocket()
    existing.connectToServer(instance_name)

    if existing.waitForConnected(500):
        existing.write(b"SHOW")
        existing.flush()
        existing.waitForBytesWritten(500)
        existing.disconnectFromServer()
        sys.exit(0)

    QLocalServer.removeServer(instance_name)
    instance_server=QLocalServer()
    instance_server.setSocketOptions(
        QLocalServer.SocketOption.UserAccessOption)

    if not instance_server.listen(instance_name):
        sys.exit(1)

    app.setDesktopFileName("com.hexane.synapse")
    icon=QIcon(str(Path(__file__).with_name("interlock.svg")))
    app.setWindowIcon(icon)
    w=Synapse()
    w.setWindowIcon(icon)
    screen=app.primaryScreen().availableGeometry()
    w.resize(min(720,screen.width()-40),min(680,screen.height()-60))
    w.setup_tray(icon)

    def show_existing():
        while instance_server.hasPendingConnections():
            client=instance_server.nextPendingConnection()
            w.open_dashboard()
            client.disconnectFromServer()
            client.deleteLater()

    instance_server.newConnection.connect(show_existing)

    if "--background" not in sys.argv:
        w.show()
    elif not QSystemTrayIcon.isSystemTrayAvailable():
        w.showMinimized()

    sys.exit(app.exec())

