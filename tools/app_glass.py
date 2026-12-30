"""Inspect desktop effects or adjust only GNOME Terminal's default profile."""
import json
import os
import sys
import uuid
from pathlib import Path
from gi.repository import Gio, GLib

PROFILE = 'org.gnome.Terminal.Legacy.Profile'
LIST = 'org.gnome.Terminal.ProfilesList'
STATE = Path(GLib.get_user_state_dir())/'hexane-lunar'/'terminal-glass-v1.json'
TARGET = {'use-theme-transparency':False, 'background-transparency-percent':15,
          'use-transparent-background':True}


def inspect_desktop():
    source=Gio.SettingsSchemaSource.get_default()
    for name,key in [('org.gnome.desktop.interface','gtk-theme'),
                     ('org.gnome.desktop.interface','color-scheme'),
                     ('org.gnome.shell','enabled-extensions')]:
        if source.lookup(name,True):
            value=Gio.Settings.new(name).get_value(key).unpack()
            if isinstance(value,list):
                value=[v for v in value if any(k in v.lower() for k in ('glass','blur','transpar','opacity','compiz','frost'))]
            print(key,value)
    for v in ('3.0','4.0'):
        css=Path(GLib.get_user_config_dir())/('gtk-'+v)/'gtk.css'
        if css.is_file():
            import re
            text=re.sub(r'/\* (?:Hexane Lunar v1|HEXANE Moon Grey) -? ?start \*/.*?/\* (?:Hexane Lunar v1|HEXANE Moon Grey) -? ?end \*/','',css.read_text(errors='replace'),flags=re.S)
            print('GTK',v,'additional translucency rules',len(re.findall(r'rgba\(|opacity\s*:|transparent',text,re.I)))


def profile(saved=None):
    source=Gio.SettingsSchemaSource.get_default()
    if not source or not all(source.lookup(n,True) for n in (LIST,PROFILE)):
        raise ValueError('GNOME Terminal profiles unavailable. No changes made.')
    profiles=Gio.Settings.new(LIST)
    ident=str(uuid.UUID(saved or profiles.get_string('default')))
    if ident not in profiles.get_strv('list'):
        raise ValueError('Profile unavailable. No changes made.')
    path='/org/gnome/terminal/legacy/profiles:/:'+ident+'/'
    return ident,Gio.Settings.new_with_path(PROFILE,path)


def values(p):
    return {k:p.get_value(k).unpack() for k in TARGET if p.props.settings_schema.has_key(k)}


def write(p,changes):
    for k,v in changes.items():
        if not p.is_writable(k):
            raise ValueError('Locked setting '+k)
    p.delay()
    try:
        for k,v in changes.items():
            if v is None:
                p.reset(k)
            elif not p.set_value(k,GLib.Variant('b' if isinstance(v,bool) else 'i',v)):
                raise ValueError('Cannot set '+k)
        p.apply()
        Gio.Settings.sync()
    except Exception:
        p.revert()
        raise


def change(ident,p,mode,state):
    now=values(p)
    if mode=='--check':
        print('Terminal',now or 'No native transparency keys')
        return
    if mode=='--undo':
        data=json.loads(state.read_text())
        if data['profile']!=ident or any(now.get(k)!=v for k,v in data['applied'].items()):
            raise ValueError('Profile changed since installation. Preserving your edits.')
        write(p,data['before'])
        state.unlink()
        print('Original Terminal settings restored.')
        return
    if not {'use-transparent-background','background-transparency-percent'} <= now.keys():
        raise ValueError('This Terminal build lacks native transparency controls. No changes made.')
    changes={k:TARGET[k] for k in now if now[k]!=TARGET[k]}
    if not changes:
        print('Terminal already configured.')
        return
    if state.exists():
        raise ValueError('Backup exists. Preserving manual changes.')
    before={}
    for k in changes:
        old=p.get_user_value(k)
        before[k]=None if old is None else old.unpack()
    state.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with state.open('x') as f:
        json.dump(dict(profile=ident,before=before,applied=changes),f)
        f.flush()
        os.fsync(f.fileno())
    try:
        write(p,changes)
    except Exception:
        if values(p)==now:
            state.unlink()
        raise
    print('Terminal background set to 15% transparency. Open a new Terminal window.')


def main():
    if os.getuid()==0 or sys.argv[1:] not in (['--check'],['--apply'],['--undo']):
        sys.exit('Run without sudo with --check, --apply or --undo.')
    mode=sys.argv[1]
    if mode=='--check':
        inspect_desktop()
    if mode=='--undo' and not STATE.exists():
        sys.exit('No Terminal change to undo.')
    saved=json.loads(STATE.read_text())['profile'] if mode=='--undo' else None
    change(*profile(saved),mode,STATE)


if __name__=='__main__':
    try:
        main()
    except Exception as e:
        sys.exit('Lunar Glass • '+str(e))
