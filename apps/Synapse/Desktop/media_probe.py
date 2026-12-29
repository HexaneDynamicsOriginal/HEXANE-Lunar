from gi.repository import Gio, GLib
import json

bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)

def call(name,path,interface,method,args=None):
    return bus.call_sync(
        name,path,interface,method,args,None,
        Gio.DBusCallFlags.NONE,1000,None
    ).unpack()

names=call(
    "org.freedesktop.DBus",
    "/org/freedesktop/DBus",
    "org.freedesktop.DBus",
    "ListNames"
)[0]

players={}

for name in sorted(names):
    if not name.startswith("org.mpris.MediaPlayer2."):
        continue

    try:
        properties=call(
            name,
            "/org/mpris/MediaPlayer2",
            "org.freedesktop.DBus.Properties",
            "GetAll",
            GLib.Variant(
                "(s)",("org.mpris.MediaPlayer2.Player",))
        )[0]

        players[name]=properties
    except GLib.Error:
        continue

print(json.dumps(players,default=str))