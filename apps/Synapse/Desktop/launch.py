"""Run the installed checkout with an optional Qt observer. Do not edit the project."""
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
sys.path.insert(0, str(Path(__file__).resolve().parent))
from model import (ROOT, PROJECT, Device, prepare, network_info, firewall_summary,
                   files_snapshot, MAX_BYTES, ACTIONS)

def qt():
    global QProcess, QTimer, QMessageBox
    from PySide6.QtCore import QProcess, QTimer
    from PySide6.QtWidgets import QMessageBox

def notice(title, text):
    try:
        subprocess.Popen(['/usr/bin/notify-send','--app-name=Synapse','--icon=phone-symbolic',
                         '--',title,text],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError:
        pass

def dialog(title, text, yes=None):
    box = QMessageBox()
    from PySide6.QtCore import Qt
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setWindowTitle('Synapse')
    box.setText(title)
    if len(text) > 500 or text.count('\n') > 9:
        box.setInformativeText(text.split('\n',1)[0] + '\nOpen the details to review the full list.')
        box.setDetailedText(text)
    else:
        box.setInformativeText(text)
    if yes:
        accept = box.addButton(yes,QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(cancel)
        box.setEscapeButton(cancel)
        box.exec()
        return box.clickedButton() == accept
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()
    return False

class Native:
    def __init__(self,window):
        self.window = window
        self.device = Device()
        self.prev = None
        self.busy = False
        self.restarts = 0
        self.child = QProcess(window)
        self.child.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        self.child.started.connect(self.started)
        self.child.readyReadStandardOutput.connect(self.read_actions)
        self.child.finished.connect(self.finished)
        self.closed = False
        from PySide6.QtWidgets import QApplication
        QApplication.instance().aboutToQuit.connect(self.stop)
        # The network worker emits this signal. Only the Qt GUI thread may touch QProcess.
        from PySide6.QtCore import QObject, Qt, Slot
        owner = self
        class StatusRelay(QObject):
            @Slot(str)
            def deliver(self, msg):
                owner.message(msg)
        self.relay = StatusRelay(window)
        window.update.connect(self.relay.deliver, Qt.ConnectionType.QueuedConnection)
        self.timer = QTimer(window)
        self.timer.timeout.connect(self.flush)
        self.timer.start(450)
        self.start()

    def start(self):
        if self.closed:
            return
        self.buf = b''
        self.child.start('/usr/bin/python3',['-I','-B',str(ROOT/'bridge.py')])

    def started(self):
        self.prev = None
        self.flush()

    def stop(self):
        self.closed = True
        self.timer.stop()
        self.child.closeWriteChannel()
        if not self.child.waitForFinished(650):
            self.child.terminate()
            self.child.waitForFinished(400)

    def finished(self,*_):
        if not self.closed and self.restarts < 3:
            self.restarts += 1
            QTimer.singleShot(self.restarts*2500,self.start)

    def message(self, text):
        self.device.update(self.window.engine, text)
        # Avoid one D-Bus signal per 32 KiB block. The timer publishes progress.
        if not text.startswith(('Sending ', 'Receiving ')):
            self.flush()

    def flush(self):
        if self.closed or self.child.state() != QProcess.ProcessState.Running:
            return
        state = self.device.update(self.window.engine)
        if state != self.prev and self.child.bytesToWrite() < 16384:
            self.child.write((json.dumps(state)+'\n').encode())
            self.prev = state

    def read_actions(self):
        self.buf += bytes(self.child.readAllStandardOutput())
        while b'\n' in self.buf:
            line, self.buf = self.buf.split(b'\n',1)
            if len(line) > MAX_BYTES + 512:
                continue
            try:
                request = json.loads(line)
                QTimer.singleShot(0, lambda req=request: self.run_action(req))
            except ValueError:
                continue
        if len(self.buf) > MAX_BYTES + 512:
            self.buf = b''

    def run_action(self,req):
        if self.closed or self.busy or not isinstance(req,dict):
            return
        self.busy = True
        try:
            w = self.window
            action = req.get('action')
            if action not in ACTIONS and action != 'offer':
                return
            if action in ('offer','clipboard','pick') and not self.device.update(w.engine)['Connected']:
                notice('Phone offline','Connect your phone before sharing.')
                return
            if action == 'show':
                w.open_dashboard()
            elif action == 'pick':
                self.pick()
            elif action == 'offer':
                self.share(req.get('paths', []))
            elif action == 'received':
                folder = Path.home()/'Documents/Synapse/Received'
                folder.mkdir(parents=True, exist_ok=True)
                subprocess.Popen(['/usr/bin/xdg-open',str(folder)],stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            elif action == 'diagnostics':
                self.diagnose()
            elif action == 'history':
                w.open_dashboard()
                w.history()
            elif action == 'clipboard':
                # Reuse the app's default-No confirmation. No clipboard data is on D-Bus.
                w.open_dashboard()
                w.send_clipboard()
        except (ValueError,OSError) as err:
            dialog('Could not complete that request',str(err))
        except Exception:
            notice('Synapse Native','Open the dashboard to finish this action.')
        finally:
            self.busy = False

    def pick(self):
        from PySide6.QtWidgets import QFileDialog
        paths,_ = QFileDialog.getOpenFileNames(None,'Send to phone')
        if paths:
            self.share(paths, confirm=False)

    def share(self,paths,confirm=True):
        w = self.window
        first = files_snapshot(paths)
        engine = w.engine
        if not self.device.update(engine)['Connected']:
            raise ValueError('The phone disconnected. No files were queued.')
        client = engine.client
        count = len(first)
        if confirm:
            names = '\n'.join(first)
            amount = sum(row[2] for row in first.values())
            if not dialog('Send to your paired phone?',f'{count} file(s)  ·  {amount:,} bytes\n\n{names}', 'Send'):
                return
        if (w.engine is not engine or engine.client is not client or
                not self.device.update(engine)['Connected'] or first != files_snapshot(paths)):
            raise ValueError('The selection or connection changed. No files were queued.')
        w.enqueue(list(first))
        notice('QuickDrop',f'{count} file(s) queued. Accept the transfer on your phone.')

    def diagnose(self):
        engine = self.window.engine
        now = self.device.update(engine)
        if not now['Listening']:
            dialog('Synapse is not listening', 'Check your Wi-Fi and the pairing panel in the dashboard.')
            return
        addr, port = engine.listener.getsockname()[:2]
        iface, subnet = network_info(addr)
        detail = f'Listening on {addr}:{port}\nNetwork: {iface or "unknown"}  {subnet}\n\n'
        detail += ('Phone authenticated.' if now['Connected'] else
                   'Waiting for the phone. Confirm both devices are on the same network.')
        if not Path('/usr/sbin/ufw').exists() or not Path('/usr/bin/pkexec').exists():
            dialog('Connection details',detail+'\nUFW inspection is unavailable on this system.')
            return
        if not dialog('Connection details',detail+
                      '\n\nReading UFW status may ask for your password. No rules will change.',
                      'Check firewall'):
            return
        try:
            result = subprocess.run(['/usr/bin/pkexec','/usr/sbin/ufw','status'],timeout=50,
                                    capture_output=True,text=True)
            summary = (firewall_summary(result.stdout,iface,subnet) if result.returncode == 0
                       else 'Firewall check cancelled or unavailable.')
        except (OSError, subprocess.SubprocessError):
            summary = 'Could not read firewall status.'
        dialog('Firewall report',detail+'\n\n'+summary)

def attach(window):
    try:
        window._hexane_native = Native(window)
    except Exception:
        traceback.print_exc()
        notice('Synapse Native','Desktop integration unavailable. Synapse will continue normally.')

def run():
    path = PROJECT/'main.py'
    os.chdir(PROJECT)
    sys.path.insert(0,str(PROJECT))
    probe = '--probe' in sys.argv
    try:
        code = prepare(path)
        qt()
        if probe:
            from PySide6.QtWidgets import QWidget
            import zeroconf, cryptography
            from main import Synapse
            if not issubclass(Synapse,QWidget):
                raise ValueError('Expected a PySide6 Synapse window')
            return
    except Exception:
        if probe:
            raise
        print('Native add-on incompatible. Running original Synapse.',file=sys.stderr)
        os.execv(sys.executable,[sys.executable, str(path), '--background'])
    # Keep main.py as __file__ so all icon, media and relative file lookups still work.
    sys.argv[0] = str(path)
    ns = dict(__name__='__main__',__file__=str(path),__package__=None,
              _hexane_desktop_attach=attach)
    exec(code,ns)

if __name__ == '__main__':
    run()
