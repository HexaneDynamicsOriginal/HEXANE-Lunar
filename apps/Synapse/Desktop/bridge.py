"""A private pipe to the Qt parent keeps the venv independent of system PyGObject."""
import json
import os
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gi.repository import Gio, GLib
from model import BUS, OBJ, TYPES, EMPTY, ACTIONS, valid_files, MAX_BYTES

XML = f"""<node><interface name="{BUS}">
 <method name="Activate"><arg type="s" direction="in" name="action"/></method>
 <method name="OfferFiles"><arg type="as" direction="in" name="paths"/></method>
 {''.join(f'<property name="{k}" type="{t}" access="read"/>' for k,t in TYPES.items())}
</interface></node>"""

class Bridge:
    def __init__(self):
        self.state = EMPTY.copy()
        self.loop = GLib.MainLoop()
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.interface = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        self.reg = self.bus.register_object(OBJ, self.interface, self.method, self.get_prop, None)
        self.owner = Gio.bus_own_name_on_connection(self.bus, BUS, Gio.BusNameOwnerFlags.DO_NOT_QUEUE,
                                                     None, lambda *_: self.loop.quit())
        self.buf = b''
        self.output = b''
        self.writer = None
        os.set_blocking(1,False)
        self.reader = GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, 0,
            GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self.read_state)

    def get_prop(self, conn, sender, path, interface, prop):
        return GLib.Variant(TYPES[prop], self.state[prop])

    def method(self, conn, sender, path, interface, method, args, invocation):
        value, = args.unpack()
        if method == 'Activate' and value in ACTIONS:
            data = {'action':value}
        elif method == 'OfferFiles' and valid_files(value):
            data = {'action':'offer','paths':value}
        else:
            invocation.return_dbus_error(BUS+'.InvalidRequest', 'Unsupported action or file selection.')
            return
        if not self.state['Connected'] and data['action'] in ('offer','pick','clipboard'):
            invocation.return_dbus_error(BUS+'.Offline', 'Connect your phone in Synapse first.')
            return
        if self.output:
            invocation.return_dbus_error(BUS+'.Busy', 'Please retry in a moment.')
            return
        self.output = (json.dumps(data)+'\n').encode()
        self.writer = GLib.unix_fd_add_full(GLib.PRIORITY_DEFAULT, 1,
            GLib.IO_OUT | GLib.IO_HUP | GLib.IO_ERR, self.write_action)
        invocation.return_value(GLib.Variant('()',()))

    def write_action(self, fd, condition):
        try:
            count = os.write(fd, self.output)
            self.output = self.output[count:]
            return bool(self.output)
        except BlockingIOError:
            return True
        except OSError:
            self.loop.quit()
            return False

    def read_state(self, fd, condition):
        chunk = os.read(fd, 8192)
        if not chunk:
            self.loop.quit()
            return False
        self.buf += chunk
        while b'\n' in self.buf:
            line, self.buf = self.buf.split(b'\n',1)
            try:
                new = json.loads(line)
                if not isinstance(new,dict) or new.keys() != TYPES.keys():
                    continue
                changed = {k:GLib.Variant(TYPES[k],v) for k,v in new.items() if v != self.state[k]}
                if changed:
                    self.state = new
                    self.bus.emit_signal(None,OBJ,'org.freedesktop.DBus.Properties',
                        'PropertiesChanged',GLib.Variant('(sa{sv}as)',(BUS, changed, [])))
            except (TypeError,ValueError,OverflowError):
                continue
        if len(self.buf)>MAX_BYTES:
            self.loop.quit()
            return False
        return True

if __name__ == '__main__':
    bridge = Bridge()
    bridge.loop.run()
