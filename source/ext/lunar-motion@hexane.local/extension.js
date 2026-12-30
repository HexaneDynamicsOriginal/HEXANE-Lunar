import Shell from 'gi://Shell';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import St from 'gi://St';
import Meta from 'gi://Meta';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {getPointerWatcher} from 'resource:///org/gnome/shell/ui/pointerWatcher.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const E=Clutter.AnimationMode;
function session(){return Main.extensionManager.lookup('lunar@hexane.local')?.stateObj?._session;}
function normal(actor){return actor?.meta_window?.get_window_type()===Meta.WindowType.NORMAL;}
function frame(m){
    const k=Math.max(m.width/1920,m.height/1080)*1.030;
    const w=Math.ceil(1920*k),h=Math.ceil(1080*k);
    return {width:w,height:h,x:Math.floor((m.width-w)/2),y:Math.floor((m.height-h)/2),k};
}
function shift(m,x,y,strength,k){
    const norm=v=>Math.min(1,Math.max(-1,v*2-1));
    const dx=norm((x-m.x)/m.width),dy=norm((y-m.y)/m.height);
    const distance=strength*k;
    return [[-dx*distance*.32,-dy*distance*.32],[dx*distance,dy*distance]];
}
function curve(actor,properties,mode,duration){
    if(!actor)return false;
    let hit=false;
    for(const name of properties){
        const t=actor.get_transition(name);
        if(!t||t.get_duration()<1||t.get_duration()>750)continue;
        hit=true;
        if(duration&&t.get_elapsed_time()<45)t.set_duration(duration);
        t.set_progress_mode(mode);
    }
    return hit;
}

export default class LunarMotion extends Extension {
    enable(){
        this.links=[];this.tasks=new Map();this.warned=new Set();
        this.prefs=this.getSettings();this.onBattery=null;
        this.token=new Gio.Cancellable();
        this.bg=new Gio.Settings({schema_id:'org.gnome.desktop.background'});
        this.ui=new Gio.Settings({schema_id:'org.gnome.desktop.interface'});
        this.listen(this.prefs,'changed',()=>this.configure());
        this.listen(St.Settings.get(),'notify::enable-animations',()=>this.configure());
        this.try('motion',()=>this.motion());
        this.try('cards',()=>this.cards());
        this.try('sky',()=>this.sky());
        this.configure();
    }
    try(tag,fn){
        try{return fn();}catch(e){
            if(this.warned&&!this.warned.has(tag)){this.warned.add(tag);console.warn('Lunar 4 '+tag+': '+e);}
        }
        return undefined;
    }
    listen(o,s,fn,after=false){
        if(!o?.connect)return;
        this.try(s,()=>{
            const cb=(...args)=>this.try(s,()=>fn(...args));
            this.links.push([o,after?o.connect_after(s,cb):o.connect(s,cb)]);
        });
    }
    later(name,ms,fn){
        this.stop(name);
        const invoke=()=>{
            this.tasks.delete(name);
            if(this.token)this.try(String(name),fn);
            return GLib.SOURCE_REMOVE;
        };
        this.tasks.set(name,ms?GLib.timeout_add(GLib.PRIORITY_DEFAULT,ms,invoke):GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE,invoke));
    }
    stop(name){
        const id=this.tasks.get(name);
        if(id)GLib.Source.remove(id);
        this.tasks.delete(name);
    }
    get animate(){return St.Settings.get().enable_animations&&!Main.sessionMode.isLocked;}
    configure(){
        this.zoom=this.animate?this.prefs.get_int('zoom')/100:1;
        this.try('glass style',()=>{
            if(this.prefs.get_boolean('glass'))this.bin?.add_style_class_name('lunar-four');
            else this.bin?.remove_style_class_name('lunar-four');
        });
        this.try('glass',()=>this.frost());
        this.later('sync',60,()=>this.sync());
    }
    motion(){
        const wm=global.window_manager;
        // Use Mutter's own actors, completion handlers and cancellation path.
        this.listen(wm,'map',(_wm,a)=>{
            if(!this.animate||!normal(a)||session()?.options?.spring===false)return;
            // GNOME 46 awaits the overview before installing its transitions.
            const w=a.meta_window;
            let retries=3;
            const tune=()=>{
                if(!this.animate||w.get_compositor_private()!==a||Main.overview.visible)return;
                const d=this.prefs.get_int('duration');
                const ready=curve(a,['scale-x','scale-y'],E.EASE_OUT_BACK,d);
                if(!ready && retries>0){
                    retries--;
                    this.later(Symbol("open"),16,tune);
                    return;
                }
                curve(a,['opacity'],E.EASE_OUT_CUBIC,d);
            };
            this.later(Symbol('open'),0,tune);
        },true);
        this.listen(wm,'size-changed',(_wm,a)=>{
            if(!this.animate||!normal(a)||!this.prefs.get_boolean('resize')||!a.__animationInfo)return;
            const d=Math.round(this.prefs.get_int('duration')*.88);
            curve(a.__animationInfo.clone,['x','y','scale-x','scale-y','opacity'],E.EASE_IN_OUT_CUBIC,d);
            curve(a,['translation-x','translation-y','scale-x','scale-y'],E.EASE_IN_OUT_CUBIC,d);
        },true);
        for(const s of ['minimize','unminimize'])this.listen(wm,s,(_wm,a)=>{
            if(!this.animate||!normal(a)||session()?.options?.targets===false)return;
            // Magic Lamp owns the effect when enabled. Never add another animation on top.
            if(Main.extensionManager.lookup('zorin-magic-lamp-effect@zorinos.com')?.stateObj?.enabled===true)return;
            const [ok,geo]=a.meta_window.get_icon_geometry();
            if(!ok||geo.width<1||geo.height<1||!a.get_transition('scale-x'))return;
            curve(a,['x','y','scale-x','scale-y','opacity'],s==='minimize'?E.EASE_IN_OUT_CUBIC:E.EASE_OUT_CUBIC,this.prefs.get_int('duration'));
        },true);
    }
    frost(){
        if(!this.bin)return;
        const want=this.bin.mapped&&this.bin.get_n_children()>0&&this.prefs.get_boolean('glass')&&
            !Main.sessionMode.isLocked&&!session()?.eco&&session()?.settings?.get_boolean('blur')!==false;
        if(!want&&this.effect){this.bin.remove_effect(this.effect);this.effect=null;}
        if(want&&!this.effect&&Shell.BlurEffect&&Shell.BlurMode){
            const effect=new Shell.BlurEffect({mode:Shell.BlurMode.BACKGROUND,brightness:.84});
            if('radius' in effect)effect.radius=17;
            else if('sigma' in effect)effect.sigma=8;
            else return;
            this.bin.add_effect_with_name('lunar-four-frost',effect);
            this.effect=effect;
        }
    }
    cards(){
        this.bin=Main.messageTray?._bannerBin;
        const adjust=()=>{
            if(!this.animate||!this.prefs.get_boolean('glass'))return;
            const motion=this.bin.get_transition('y');
            if(!motion||this.bannerMotion===motion)return;
            this.bannerMotion=motion;
            const entering=Main.messageTray._banner?.get_parent()===this.bin&&this.bin.opacity<128;
            curve(this.bin,['y'],entering?E.EASE_OUT_CUBIC:E.EASE_IN_OUT_CUBIC,entering?265:205);
            curve(this.bin,['opacity'],entering?E.EASE_OUT_QUAD:E.EASE_IN_QUAD,entering?210:205);
        };
        this.listen(this.bin,'notify::mapped',()=>this.frost());
        this.listen(this.bin,'notify::y',adjust);
        this.listen(this.bin,'child-added',()=>this.later('card',0,()=>{adjust();this.frost();}));
        this.listen(this.bin,'child-removed',()=>{this.bannerMotion=null;this.frost();});
    }
    sky(){
        const sync=()=>this.later('sync',100,()=>this.sync());
        for(const [obj,names] of [
            [Main.layoutManager,['monitors-changed']],
            [global.display,['in-fullscreen-changed','notify::focus-window']],
            [global.workspace_manager,['active-workspace-changed']],
            [global.window_manager,['map','destroy','unminimize','minimize','switch-workspace']],
            [Main.overview,['showing','hidden']],
            [Main.sessionMode,['updated']],
            [this.bg,['changed::picture-uri','changed::picture-uri-dark','changed::picture-options']],
            [this.ui,['changed::color-scheme']],
        ])for(const s of names)this.listen(obj,s,sync);
        const token=this.token;
        Gio.DBusProxy.new_for_bus(Gio.BusType.SYSTEM,Gio.DBusProxyFlags.NONE,null,
            'org.freedesktop.UPower','/org/freedesktop/UPower','org.freedesktop.UPower',token,(_obj,result)=>{
                if(this.token!==token)return;
                this.try('battery',()=>{
                    const p=Gio.DBusProxy.new_for_bus_finish(result);
                    const update=()=>{this.onBattery=p.get_cached_property('OnBattery')?.unpack()??null;sync();};
                    this.listen(p,'g-properties-changed',update);update();
                });
            });
    }
    source(){
        const dark=this.ui.get_string('color-scheme')==='prefer-dark';
        const uri=this.bg.get_string(dark?'picture-uri-dark':'picture-uri');
        if(!uri.startsWith('file:///')||this.bg.get_string('picture-options')!=='zoom')return null;
        const path=Gio.File.new_for_uri(uri).get_path();
        return path&&GLib.path_get_dirname(path)===GLib.get_user_state_dir()+'/hexane-lunar/selene-v1'&&/^luna-[0-9]+[.]jpg$/.test(GLib.path_get_basename(path))?path:null;
    }
    clearSky(){
        this.watch?.remove();this.watch=null;
        this.root?.destroy();this.root=null;this.planes=null;this.layoutKey=null;
    }
    sync(){
        const m=Main.layoutManager.primaryMonitor;
        const file=this.source();
        if(file!==this.file){
            this.file=file;this.images=null;this.failed=false;
            this.clearSky();
        }
        if(!file||!m||!this.animate||!this.prefs.get_boolean('depth')||
            (this.onBattery!==false&&!this.prefs.get_boolean('unplugged'))){
            this.clearSky();return;
        }
        const key=[m.x,m.y,m.width,m.height].join(',');
        // Only Meta.BackgroundGroup is kept beneath windows by Mutter.
        // Never mount a generic St widget directly into global.window_group.
        const layer=Main.layoutManager._backgroundGroup;
        if(!(layer instanceof Meta.BackgroundGroup)||layer.get_parent()!==global.window_group){
            this.clearSky();return;
        }
        if(key!==this.layoutKey||(this.root&&this.root.get_parent()!==layer))this.clearSky();
        const blocked=Main.overview.visible||m.inFullscreen||session()?.focus||
            global.display.get_tab_list(Meta.TabList.NORMAL,global.workspace_manager.get_active_workspace())
                .some(w=>w.get_monitor()===m.index&&!w.skip_taskbar&&!w.minimized&&w.showing_on_its_workspace());
        if(!this.images){
            if(!this.proc&&!this.failed)this.prepare(file);
            return;
        }
        if(!this.root){
            const r=frame(m);
            this.root=new St.Widget({reactive:false,clip_to_allocation:true,x:m.x,y:m.y,width:m.width,height:m.height,layout_manager:new Clutter.FixedLayout(),opacity:255});
            this.planes=this.images.map(uri=>{
                const a=new St.Widget({reactive:false,x:r.x,y:r.y,width:r.width,height:r.height,
                    style:'background-image: url("'+uri+'");background-size: cover;'});
                this.root.add_child(a);return a;
            });
            const root=this.root;
            const destroyed=root.connect('destroy',()=>{
                root.disconnect(destroyed);
                if(this.root!==root)return;
                this.watch?.remove();this.watch=null;
                this.root=null;this.planes=null;this.layoutKey=null;
            });
            layer.add_child(root);
            if(root.get_parent()!==layer){this.clearSky();return;}
            this.layoutKey=key;
        }
        // Keep the exact same composition behind every window. Only pause input.
        if(blocked){
            this.watch?.remove();this.watch=null;
            return;
        }
        if(!this.watch){
            let [lastX,lastY]=global.get_pointer();
            this.watch=getPointerWatcher().addWatch(50,(x,y)=>{
                const travel=Math.hypot(x-lastX,y-lastY);
                lastX=x;lastY=y;
                if(!this.planes||!travel)return;
                const k=frame(m).k;
                const positions=shift(m,x,y,this.prefs.get_int('distance'),k);
                // Limit catch-up after the cursor travelled across another window.
                const cap=travel*k*.075;
                this.planes.forEach((a,i)=>{
                    const dx=positions[i][0]-(a.translation_x||0);
                    const dy=positions[i][1]-(a.translation_y||0);
                    const amount=Math.min(1,cap/Math.max(.0001,Math.hypot(dx,dy)));
                    a.ease({translation_x:(a.translation_x||0)+dx*amount,
                        translation_y:(a.translation_y||0)+dy*amount,duration:205,mode:E.EASE_OUT_QUAD});
                });
            });
        }
    }
    prepare(file){
        const token=this.token;
        const proc=this.proc=Gio.Subprocess.new(['/usr/bin/python3','-I','-B',this.path+'/layers.py',file],
            Gio.SubprocessFlags.STDOUT_PIPE|Gio.SubprocessFlags.STDERR_PIPE);
        proc.communicate_utf8_async(null,token,(_p,res)=>{
            if(this.token!==token)return;
            this.proc=null;
            this.try('separate sky',()=>{
                if(this.file===file){
                    this.failed=true;
                    const [,out,err]=proc.communicate_utf8_finish(res);
                    const paths=out.trim().split('\n');
                    if(!proc.get_successful()||paths.length!==2||!paths.every(p=>/^file:\/\/\/[^"\s]+[.]png$/.test(p)))throw Error(err.slice(-175)||'Missing layers');
                    this.images=paths;this.failed=false;
                }
                this.sync();
            });
        });
    }
    disable(){
        this.token.cancel();this.token=null;
        if(this.proc)this.try('stop helper',()=>this.proc.force_exit());
        this.proc=null;
        for(const [o,id] of this.links)this.try('disconnect',()=>o.disconnect(id));
        for(const id of this.tasks.values())GLib.Source.remove(id);
        this.tasks.clear();this.links=[];
        this.clearSky();
        if(this.effect)this.try('cleanup blur',()=>this.bin.remove_effect(this.effect));
        this.effect=null;
        this.bin?.remove_style_class_name('lunar-four');
        this.bin=this.bannerMotion=this.images=this.file=this.bg=this.ui=this.prefs=null;
        this.zoom=1.13;
    }
}
