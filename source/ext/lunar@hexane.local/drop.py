"""A real GTK drag destination, using only Synapse Native's review handoff."""
from gi.repository import Gio, GLib
from urllib.parse import urlsplit, unquote
from pathlib import Path
import gi
import os
import json
import re

BUS='com.hexane.Synapse1'
OBJECT='/com/hexane/Synapse1'

def paths_for(uris):
    if not uris or len(uris)>64:
        raise ValueError('Choose 1–64 local files')
    files=[]
    for uri in uris:
        if not uri.isprintable() or len(uri)>12300 or re.search('%(?![0-9a-fA-F]{2})',uri):
            raise ValueError('Invalid file address')
        item=urlsplit(uri)
        if item.scheme!='file' or item.netloc not in ('','localhost') or item.query or item.fragment:
            raise ValueError('Choose local files from Files')
        name=unquote(item.path,errors='strict')
        if not name.startswith('/') or len(name.encode())>4095 or not name.isprintable():
            raise ValueError('Invalid filename')
        path=Path(name)
        if path.is_symlink() or not path.is_file() or not os.access(name,os.R_OK):
            raise ValueError('Choose readable files, no links or folders')
        if path.stat().st_size>2**31:
            raise ValueError('Choose files up to 2 GiB each')
        if name not in files:
            files.append(name)
    if len(json.dumps(files).encode())>=65536:
        raise ValueError('Choose fewer files')
    return files

def call(iface,method,sig,args):
    return Gio.bus_get_sync(Gio.BusType.SESSION,None).call_sync(
        BUS,OBJECT,iface,method,GLib.Variant(sig,args),None,
        Gio.DBusCallFlags.NO_AUTO_START,1200,None).unpack()

def connected():
    try:
        return call('org.freedesktop.DBus.Properties','Get','(ss)',(BUS,'Connected'))[0] is True
    except GLib.Error:
        return False

def offer(uris):
    return call(BUS,'OfferFiles','(as)',(paths_for(uris),))

def main():
    gi.require_version('Gtk','3.0')
    from gi.repository import Gtk, Gdk
    GLib.set_prgname('hexane-quickdrop')
    window=Gtk.Window(title='Hexane QuickDrop')
    window.set_decorated(False)
    window.set_resizable(False)
    window.set_skip_taskbar_hint(True)
    window.set_skip_pager_hint(True)
    window.set_accept_focus(False)
    window.set_keep_above(True)
    window.set_app_paintable(True)
    screen=window.get_screen()
    if screen.get_rgba_visual() and screen.is_composited():
        window.set_visual(screen.get_rgba_visual())
    window.set_name('hexane-drop')
    css=Gtk.CssProvider()
    css.load_from_data(b"""
        #hexane-drop { background: transparent; color: white; }
        #hexane-card { border: 1px solid rgba(255,255,255,0.36);
          color: #f7f8ff; border-radius: 0 0 26px 26px; background: rgba(22,25,34,0.96); padding: 17px 26px; }
        #hexane-card.active { background: #244857; border-color: #94eee4; }
        #hexane-card label { color: #cdd5e6; font-size: 14px; }
        #hexane-card #device { font-weight: bold; color: white; font-size: 17px; }
        #hexane-card button { background: transparent; box-shadow: none; border: none; color: white; }
    """)
    Gtk.StyleContext.add_provider_for_screen(screen,css,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    card=Gtk.Box(spacing=18)
    card.set_name('hexane-card')
    card.set_size_request(380,85)
    card.pack_start(Gtk.Image.new_from_icon_name('phone-symbolic',Gtk.IconSize.DIALOG),False,False,0)
    labels=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4)
    labels.set_valign(Gtk.Align.CENTER)
    title=Gtk.Label(label='Nothing Phone',xalign=0)
    title.set_name('device')
    subtitle=Gtk.Label(label='Drop files to review in Synapse',xalign=0)
    labels.add(title)
    labels.add(subtitle)
    card.pack_start(labels,True,True,0)
    close=Gtk.Button.new_from_icon_name('window-close-symbolic',Gtk.IconSize.BUTTON)
    close.connect('clicked',lambda *_:window.destroy())
    card.pack_end(close,False,False,0)
    window.add(card)
    window.connect('destroy',lambda *_:Gtk.main_quit())
    def received(w,context,x,y,data,info,stamp):
        ok=False
        try:
            if not 0<data.get_length()<=262144:
                raise ValueError('Choose 1–64 local files')
            offer(data.get_uris())
            ok=True
        except GLib.Error:
            subtitle.set_text('Check your connection in Synapse')
        except (ValueError,OSError) as err:
            subtitle.set_text(str(err) if type(err) is ValueError else 'Cannot read those files')
        finally:
            Gtk.drag_finish(context,ok,False,stamp)
            if ok:
                window.destroy()
    window.drag_dest_set(Gtk.DestDefaults.ALL,[Gtk.TargetEntry.new('text/uri-list',0,0)],Gdk.DragAction.COPY)
    window.connect('drag-data-received',received)
    window.connect('drag-motion',lambda *_:card.get_style_context().add_class('active') or False)
    window.connect('drag-leave',lambda *_:card.get_style_context().remove_class('active'))
    window.show_all()
    display=window.get_display()
    monitor=display.get_primary_monitor() or display.get_monitor(0)
    if monitor:
        rect=monitor.get_geometry()
        width=window.get_size()[0]
        window.move(rect.x+(rect.width-width)//2,rect.y)
    if not connected():
        subtitle.set_text('Connect your phone in Synapse')
    GLib.timeout_add_seconds(15,lambda:window.destroy() or False)
    Gtk.main()

if __name__=='__main__':
    main()
