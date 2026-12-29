"""Small shared contract. Never put a path, notification text or clipboard data in status."""
import ast
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess

BUS = 'com.hexane.Synapse1'
OBJ = '/com/hexane/Synapse1'
UUID = 'synapse-native@hexane.local'
ACTIONS = ('show', 'pick', 'clipboard', 'received', 'history', 'diagnostics')
TYPES = {'Connected':'b', 'Listening':'b', 'Battery':'i', 'Charging':'b', 'Activity':'s'}
EMPTY = dict(Connected=False, Listening=False, Battery=-1, Charging=False, Activity='')
PROJECT = Path.home() / 'Documents/Synapse/Project/Desktop'
ROOT = Path(__file__).resolve().parent
MAX_FILES = 64
MAX_BYTES = 65536

def valid_files(paths):
    return (type(paths) is list and 0 < len(paths) <= MAX_FILES and
            all(isinstance(p, str) and p.startswith('/') and len(p.encode()) <= 4095
                and all(ch.isprintable() for ch in p) for p in paths)
            and len(json.dumps(paths).encode()) < MAX_BYTES)

def files_snapshot(paths):
    if not valid_files(paths):
        raise ValueError('Choose 1–64 local files with printable names.')
    result = {}
    for raw in paths:
        path = Path(raw)
        if path.is_symlink():
            raise ValueError('Select the original file instead of its symbolic link.')
        path = path.resolve(strict=True)
        st = path.stat()
        if not stat.S_ISREG(st.st_mode) or not os.access(path, os.R_OK):
            raise ValueError('Only readable, regular files can be sent.')
        if st.st_size > 2**31:
            raise ValueError('QuickDrop supports files up to 2 GiB each.')
        if not valid_files([str(path)]):
            raise ValueError('Unsupported path.')
        result[str(path)] = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
    return result

def prepare(main_path):
    """Insert one callback in memory, after the app has made its tray and window."""
    path = str(main_path)
    tree = ast.parse(main_path.read_bytes(), path)
    cls = next((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Synapse'), None)
    methods = {f.name for f in cls.body if isinstance(f, ast.FunctionDef)} if cls else set()
    needed = {'open_dashboard', 'setup_tray', 'pick', 'send_clipboard', 'history', 'enqueue', 'begin'}
    if not needed <= methods:
        raise ValueError('Incompatible desktop API. Missing ' + ', '.join(sorted(needed-methods)))
    hooks = []
    for guard in tree.body:
        if not isinstance(guard, ast.If) or ast.unparse(guard.test) != "__name__ == '__main__'":
            continue
        for idx, stmt in enumerate(guard.body):
            if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
                continue
            fn = stmt.value.func
            if isinstance(fn, ast.Attribute) and fn.attr == 'setup_tray' and isinstance(fn.value, ast.Name):
                hooks.append((guard, idx, fn.value.id))
    if len(hooks) != 1:
        raise ValueError('Cannot identify the Synapse tray initialization safely.')
    guard, idx, name = hooks[0]
    hook = ast.parse(f'_hexane_desktop_attach({name})').body[0]
    guard.body.insert(idx+1, ast.copy_location(hook, guard.body[idx]))
    return compile(ast.fix_missing_locations(tree), path, 'exec')

class Device:
    # Only authenticated engine notifications may promote the phone to connected.
    battery = re.compile(r'Phone connected\s*•\s*Battery:\s*(\d{1,3}|unknown)%(\s*•\s*Charging)?')
    progress = re.compile(r'(Sending|Receiving) .+: (\d{1,3})% • .+')
    def __init__(self):
        self.engine = self.client = None
        self.state = EMPTY.copy()

    def update(self, engine, message=''):
        listener = getattr(engine, 'listener', None)
        client = getattr(engine, 'client', None)
        listening = False
        try:
            listening = bool(listener and listener.fileno() >= 0 and
                             listener.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN))
        except OSError:
            pass
        if engine is not self.engine or client is not self.client or not client or not listening:
            self.engine, self.client = engine, client
            self.state = EMPTY.copy()
        s = self.state
        s['Listening'] = listening
        if client and listening:
            match = self.battery.fullmatch(message)
            if match:
                level = -1 if match[1] == 'unknown' else int(match[1])
                s.update(Connected=True, Battery=level if level <= 100 else -1,
                         Charging=bool(match[2]), Activity='')
            elif message == 'Connected; waiting for telemetry':
                s.update(Connected=True, Battery=-1, Charging=False, Activity='')
            elif message in ('Waiting for phone','Disconnected'):
                s.update(EMPTY, Listening=listening)
            elif s['Connected'] and message:
                m = self.progress.fullmatch(message)
                s['Activity'] = f'{m[1]} {min(int(m[2]),100)}%' if m else ''
        return s.copy()

def network_info(address):
    try:
        links = json.loads(subprocess.check_output(
            ['ip','-j','-4','address','show'], timeout=2, stderr=subprocess.DEVNULL))
        for link in links:
            for item in link.get('addr_info',[]):
                if item.get('local') == address:
                    return link['ifname'], str(ipaddress.ip_network(
                        f"{address}/{item['prefixlen']}", strict=False))
    except (ValueError, OSError, KeyError, subprocess.SubprocessError):
        pass
    return '', ''

def firewall_summary(output, iface, subnet):
    if re.search(r'(?im)^Status:\s*inactive\s*$', output):
        return 'UFW is inactive.'
    matches = []
    for line in output.splitlines():
        rule = line.split('#',1)[0].strip()
        if re.search(r'(?<![0-9])8765(?:/tcp)?(?![0-9/])', rule) and '(v6)' not in rule:
            matches.append(rule)
    if not matches:
        return ('No explicit IPv4 rule for TCP 8765 found. Check the incoming policy. '
                'Other rules may still apply.')
    pattern = rf'^8765/tcp\s+on\s+{re.escape(iface)}\s+ALLOW(?:\s+IN)?\s+{re.escape(subnet)}$'
    exact = bool(iface and subnet and any(re.match(pattern, r) for r in matches))
    heading = ('Found a matching Wi-Fi/LAN allow rule.' if exact else
               'Check the interface and allowed source against the current network.')
    return heading + '\n' + '\n'.join(matches[:6]) + '\nRule order and other filters can affect access.'
