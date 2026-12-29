
from PySide6.QtDBus import (
    QDBusConnection,QDBusInterface,QDBusArgument
)
import subprocess
import threading

class MediaLink:
    def __init__(self):
        self.enabled=False
        self.lock=threading.Lock()

    def players(self):
        import json
        from pathlib import Path

        result=subprocess.run(
            ["/usr/bin/python3",
             str(Path(__file__).with_name("media_probe.py"))],
            capture_output=True,text=True,timeout=4,
            check=True
        )

        self.cached_properties=json.loads(result.stdout)
        return list(self.cached_properties)

    def properties(self,name):
        return self.cached_properties.get(name,{})

    def snapshot(self):
        if not self.enabled:
            return {"available":False}
        try:
            candidates=[]
            for name in self.players()[:12]:
                p=self.properties(name)
                if p:
                    candidates.append((name,p))
            if not candidates:
                return {"available":False}

            name,p=max(candidates,key=lambda x:
                x[1].get("PlaybackStatus")=="Playing")

            m=p.get("Metadata",{})
            if isinstance(m,QDBusArgument):
                m=m.asVariant()
            if not isinstance(m,dict):
                m={}

            artist=m.get("xesam:artist",[])
            if isinstance(artist,QDBusArgument):
                artist=artist.asVariant()
            if not isinstance(artist,(list,tuple)):
                artist=[]

            return {
                "art":self.artwork(m.get("mpris:artUrl","")),
                "available":True,
                "player":name,
                "title":str(m.get("xesam:title",""))[:240],
                "artist":", ".join(map(str,artist))[:160],
                "playing":p.get("PlaybackStatus")=="Playing",
                "position":max(0,int(p.get("Position",0)))//1000,
                "duration":max(0,int(m.get("mpris:length",0)))//1000,
                "play":bool(p.get("CanPlay")),
                "pause":bool(p.get("CanPause")),
                "next":bool(p.get("CanGoNext")),
                "previous":bool(p.get("CanGoPrevious")),
                "seek":bool(p.get("CanSeek"))
            }
        except Exception:
            return {"available":False}

    def artwork(self,url):
        try:
            from urllib.parse import urlsplit,unquote
            from pathlib import Path
            from PySide6.QtGui import QImageReader
            from PySide6.QtCore import QSize,QBuffer,QIODevice
            import base64
            u=urlsplit(url)
            if u.scheme!="file" or u.netloc not in ("","localhost"):return ""
            p=Path(unquote(u.path)).resolve()
            if not p.is_relative_to(Path.home()) or not p.is_file() or p.stat().st_size>8000000:return ""
            reader=QImageReader(str(p));size=reader.size()
            if not size.isValid() or size.width()*size.height()>16000000:return ""
            size.scale(QSize(192,192),__import__('PySide6.QtCore',fromlist=['Qt']).Qt.AspectRatioMode.KeepAspectRatio)
            reader.setScaledSize(size);image=reader.read();buf=QBuffer();buf.open(QIODevice.OpenModeFlag.WriteOnly)
            if image.isNull() or not image.save(buf,"JPEG",65):return ""
            data=bytes(buf.data());return base64.b64encode(data).decode() if len(data)<=18000 else ""
        except Exception:return ""

    def execute(self,command):
        if not self.enabled or not isinstance(command,dict):
            return
        state=self.snapshot()
        if not state.get("available"):
            return
        if command.get("player")!=state["player"]:
            return

        action=command.get("action")
        methods={
            "play":("Play","play"),
            "pause":("Pause","pause"),
            "next":("Next","next"),
            "previous":("Previous","previous")
        }

        args=[]
        if action=="seek":
            offset=command.get("offset")
            if not state["seek"] or type(offset)!=int:
                return
            if abs(offset)>300000:
                return
            method="Seek"
            args=[str(offset*1000)]
        elif action in methods:
            method,capability=methods[action]
            if not state[capability]:
                return
        else:
            return

        if not self.enabled:
            return

        try:
            subprocess.run([
                "gdbus","call","--session",
                "--dest",state["player"],
                "--object-path","/org/mpris/MediaPlayer2",
                "--method","org.mpris.MediaPlayer2.Player."+method,
                *args
            ],capture_output=True,timeout=2)
        except (OSError,subprocess.TimeoutExpired):
            pass

