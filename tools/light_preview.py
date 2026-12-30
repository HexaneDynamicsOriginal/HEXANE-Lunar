"""Manage a local preview without changing Zorin Appearance or installing apps."""
import fcntl
import json
import os
import sys
import zipfile

FILES = ('ext/lunar@hexane.local/glass.js',
         'ext/moon-grey@hexane.local/extension.js',
         'ext/moon-grey@hexane.local/stylesheet.css',
         'ext/quick-colours@hexane.local/extension.js')


def update(g, stable, preview, mode):
    read, sha, need = g['read'], g['sha'], g['need']
    raw = read(g['B'])
    need(raw, 'Install Lunar first.')
    record = json.loads(raw)
    need(record['roots']==[str(g[k]) for k in 'CDS'], 'Different install location.')
    need(record['version'] in ('2026.12.30.1','2026.12.30.3'), 'Use the current Lunar release.')
    changes = []
    for name in FILES:
        path = g['path'](name)
        data = read(path)
        entry = record['files'].get(name)
        need(entry and sha(data)==entry[1] and data in (stable[name], preview[name]),
             'Unrecognised file, stopping before writing. Check '+name+' or run stable Setup --repair first.')
        new = stable[name] if mode=='--undo' else preview[name]
        if data!=new:
            changes.append((path,data,new))
            entry[1]=sha(new)
    if not changes:
        return 'Already current.'
    if mode=='--check':
        return 'Compatible. No files changed.'
    g['transaction'](changes+[(g['B'],raw,json.dumps(record).encode())],[])
    return 'Updated. Sign out and back in once.'


def main():
    if len(sys.argv)!=2 or sys.argv[1] not in ('--check','--apply','--undo'):
        sys.exit('Choose --check, --apply or --undo.')
    if os.getuid()==0:
        sys.exit('Run without sudo.')
    with zipfile.ZipFile(sys.argv[0]) as z:
        stable = {n:z.read('stable/'+n) for n in FILES}
        preview = {n:z.read('preview/'+n) for n in FILES}
    import core
    core.init_desktop()
    fd=os.open(core.HOME,os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        print(update(vars(core),stable,preview,sys.argv[1]))
    finally:
        os.close(fd)


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        sys.exit('Lunar Light • '+str(exc))
