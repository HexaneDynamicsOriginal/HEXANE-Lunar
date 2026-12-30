"""Manage a local preview without changing Zorin Appearance or installing apps."""
import fcntl
import json
import os
import sys
import zipfile

PREVIEW_THREE = {
    "ext/lunar@hexane.local/desk.js": "9c5652af3294c35bdf62680171c1b4666582bf6a9141fe4f3fe9b52819e63319",
    "ext/moon-grey@hexane.local/extension.js": "53b27413a467bea6b0e023c3370bc161d09f6aef895d93f2da41b9f8f17cdcc8",
    "ext/moon-grey@hexane.local/stylesheet.css": "f3c29da7c3aa0fda8ec75f34250744df24df868bdf91026a18b65dbced88a65b"
}
PREVIEW_TWO_GLASS = '9518e19a1759c0e26dea1b44121ba9b2adcd9201f9b7840eb2f2fa6930b3dbc1'
PRIOR = {
    "ext/lunar@hexane.local/glass.js": "b95e21bcc684c1df579dad1d6a550a2b8b102423d490f66d1418d7a4f346f17d",
    "ext/moon-grey@hexane.local/extension.js": "53b27413a467bea6b0e023c3370bc161d09f6aef895d93f2da41b9f8f17cdcc8",
    "ext/moon-grey@hexane.local/stylesheet.css": "bd177b9cfa9456672e0bb89bcedac8b7a5edc4cb04b2b8a592eb6acd123984f8",
    "ext/quick-colours@hexane.local/extension.js": "a63ea56487ae132ffa607469fa98bcbd986dc7dc47f28c382bcbf903672fc634"
}

FILES = ('ext/lunar@hexane.local/desk.js',
         'ext/lunar@hexane.local/glass.js',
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
        need(entry and sha(data)==entry[1] and data is not None and
             (data in (stable[name], preview[name]) or sha(data) in (PRIOR.get(name),PREVIEW_THREE.get(name)) or
              (name.endswith('/glass.js') and sha(data)==PREVIEW_TWO_GLASS)),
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
