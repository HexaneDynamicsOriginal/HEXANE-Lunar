"""Reversible VM trial for the 2026.12.30.1 core bundled with Setup 2026.12.30.2."""
import fcntl
import json
import os
from pathlib import Path
import runpy
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BASE = {
    "ext/lunar-motion@hexane.local/extension.js": "f75c41236402f21bc94b598f5c9aaf3ba9281edca6898c0a48176a01ea6fc33f",
    "ext/lunar-popup-flow@hexane.local/extension.js": "ca189aa09383bffd98e33d1f6084c991b6943fc5cac33abe144cee3b74bba3ea",
    "ext/lunar@hexane.local/stylesheet.css": "9b9eafc0243fbd2cfe5f40112c31c2f8f3410de809ac8ff697cf777b8b8349c1",
    "ext/lunar@hexane.local/glass.js": "75ca47b4b173a10f90402130c2020b62b66153ae3ad28c25e49de746320563db",
    "ext/lunar@hexane.local/studio.py": "bddea343eebfed0640cff1a213de9b3f26a92891b3e3f403c2db03dc77944214"
}


# Permit the exact prior trial on upgrades and rollback.
PRIOR = {'ext/lunar@hexane.local/glass.js': '35dbcbe4c60017ed6f548d1dda7efa8e97a0b30f33639a852e0156cb2deae8d3'}


def change(core, originals, candidates, mode):
    need, sha, read = (core[k] for k in ('need','sha','read'))
    record = core['B']
    raw = read(record)
    need(raw, 'No managed Lunar install found.')
    info = json.loads(raw)
    need(info['version']=='2026.12.30.1', 'Expected the 2026.12.30.1 core.')
    need(info['roots']==[str(core[k]) for k in ('C','D','S')], 'Different install location.')
    changes = []
    for name, expected in BASE.items():
        path = core['path'](name)
        current = read(path)
        old, new = originals[name], candidates[name]
        need(sha(old)==expected, 'Wrong baseline archive for '+name)
        entry = info['files'].get(name)
        need(entry and entry[1]==sha(current) and current is not None and
             (current in (old,new) or sha(current)==PRIOR.get(name)),
             'Local changes or missing component, stopping before writing '+name)
        target = old if mode=='--undo' else new
        if target!=current:
            changes.append((path,current,target))
            entry[1] = sha(target)
    if not changes:
        return 'Already applied.'
    if mode=='--check':
        return f'{len(changes)} files ready. No changes made.'
    core['transaction'](changes+[(record,raw,json.dumps(info).encode())],[])
    return f'{len(changes)} files updated. Sign out and back in once.'


def main():
    if len(sys.argv)!=2 or sys.argv[1] not in ('--check','--apply','--undo'):
        sys.exit('Choose --check, --apply or --undo.')
    if os.getuid()==0:
        sys.exit('Run as your desktop user without sudo.')
    src = ROOT/'source'
    module = runpy.run_path(str(src/'__main__.py'))
    module['init_desktop']()
    core = module['init_desktop'].__globals__
    manifest = json.loads((src/'manifest.json').read_text())
    candidates = {n:(src/n).read_bytes() for n in BASE}
    for n,data in candidates.items():
        core['need'](core['sha'](data)==manifest['files'][n], 'Changed trial file '+n)
    with zipfile.ZipFile(ROOT/'Lunar-Installer.pyz') as archive:
        originals = {n:archive.read(n) for n in BASE}
    fd = os.open(core['HOME'],os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        print(change(core,originals,candidates,sys.argv[1]))
    finally:
        os.close(fd)


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        sys.exit('Lunar display trial • '+str(exc))
