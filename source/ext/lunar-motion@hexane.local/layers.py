"""Prepare separate Selene sky and Moon textures once per locally rendered phase."""
import io,os,sys,tempfile,math
from pathlib import Path
import gi,cairo
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GLib,GdkPixbuf
def split(file,root):
    if GdkPixbuf.Pixbuf.get_file_info(str(file))[1:] != (3840,2160):
        raise ValueError('Expected a 3840 by 2160 Selene render')
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    if root.is_symlink() or root.stat().st_uid!=os.getuid():raise ValueError('Unexpected cache')
    key=file.stem+'-'+str(file.stat().st_mtime_ns)
    sky=root/(key+'-sky.png');moon=root/(key+'-moon.png')
    if not all(p.is_file() and not p.is_symlink() and p.stat().st_size>4096 for p in (moon,sky)):
        pix=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(file),1920,1080,True)
        original=cairo.ImageSurface.create_from_png(io.BytesIO(pix.save_to_bufferv('png',['compression'],['1'])[1]))
        x,y,r=1055,163.5,692
        def render(target):
            sf=cairo.ImageSurface(cairo.FORMAT_ARGB32,1920,1080)
            ctx=cairo.Context(sf)
            def layer():
                ctx.set_source_surface(original,0,0);ctx.get_source().set_extend(cairo.EXTEND_REFLECT);ctx.paint()
            if target==sky:
                layer()
                # Extend the surrounding sky beneath the limb. The inner seam stays occluded.
                ctx.arc(x,y,r+2,0,math.tau);ctx.clip()
                ctx.translate(x,y);ctx.scale(.946,.946);ctx.translate(-x,-y)
                layer()
            else:
                ctx.arc(x,y,r,0,math.tau);ctx.clip();layer()
            if target==sky:
                # Blend the sky back into Zorin's static taskbar wallpaper clone.
                ctx.reset_clip();ctx.identity_matrix()
                fade=cairo.LinearGradient(0,908,0,985)
                fade.add_color_stop_rgba(0,0,0,0,0);fade.add_color_stop_rgba(1,0,0,0,1)
                ctx.set_operator(cairo.OPERATOR_DEST_OUT);ctx.set_source(fade);ctx.paint()
            with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
                sf.write_to_png(f)
            os.replace(f.name,target)
        render(sky);render(moon)
    for old in root.glob('luna-*-*.png'):
        if old not in (sky,moon) and old.name.endswith(('-sky.png','-moon.png')):old.unlink(missing_ok=True)
    return [p.as_uri() for p in (sky,moon)]
if __name__=='__main__':
    p=Path(sys.argv[1])
    expected=Path(GLib.get_user_state_dir())/'hexane-lunar/selene-v1'
    if p.parent!=expected or not p.stem.startswith('luna-') or not p.stem[5:].isdigit() or p.suffix!='.jpg' or p.is_symlink():sys.exit(2)
    print(*split(p,Path(GLib.get_user_cache_dir())/'hexane-lunar-depth-v1'),sep='\n')
