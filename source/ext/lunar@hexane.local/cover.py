"""Scale player-supplied album art in a helper. Reject redirects and non-art URLs."""
import sys
from pathlib import Path
import urllib.request
import urllib.parse
import base64
import gi
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GdkPixbuf
import stat
import os

HOSTS={'i.scdn.co','i.ytimg.com','img.youtube.com','lh3.googleusercontent.com','image-cdn-ak.spotifycdn.com'}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def source(uri):
    url=urllib.parse.urlsplit(uri)
    if url.scheme=='https' and url.netloc in HOSTS:
        return urllib.request.build_opener(NoRedirect()).open(uri,timeout=5)
    if url.scheme=='file' and not url.netloc:
        path=Path(urllib.parse.unquote(url.path))
        if path.is_absolute() and not path.is_symlink() and path.is_file():
            f=open(path,'rb',opener=lambda name,flags:os.open(name,flags|os.O_NONBLOCK|os.O_NOFOLLOW))
            if stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return f
            f.close()
    raise ValueError('Unsupported image location')

def cover(uri):
    with source(uri) as f:
        raw=f.read(2**21+1)
    if len(raw)>2**21 or not raw.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff')):
        return ''
    loader=GdkPixbuf.PixbufLoader.new()
    loader.connect('size-prepared',lambda l,w,h:l.set_size(88,88))
    loader.write(raw)
    loader.close()
    data=loader.get_pixbuf().save_to_bufferv('png',[],[])[1]
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from studio import palette
    return ','.join(map(str,palette(loader.get_pixbuf())))+'|'+base64.b64encode(data).decode('ascii')
if __name__=='__main__':
    try:
        print(cover(sys.argv[1]))
    except Exception:
        pass
