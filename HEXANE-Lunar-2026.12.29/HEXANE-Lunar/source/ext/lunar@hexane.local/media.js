import St from 'gi://St';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const DB='org.freedesktop.DBus', PATH='/org/mpris/MediaPlayer2', PLAYER='org.mpris.MediaPlayer2.Player';
const PROPS=DB+'.Properties', PREFIX='org.mpris.MediaPlayer2.';
const mid=Clutter.ActorAlign.CENTER;
const unwrap=v=>v?.deepUnpack?.()??v;
function call(bus,path,iface,method,args,cancel,cb) {
    Gio.DBus.session.call(bus,path,iface,method,args,null,Gio.DBusCallFlags.NO_AUTO_START,1800,cancel,(conn,r)=>{
        let result=null;
        try {result=conn.call_finish(r).deepUnpack();} catch (_) {}
        if (!cancel.is_cancelled()) cb?.(result?.[0]);
    });
}
export class Media {
    constructor(host,root,resize) {
        this.h=host;
        this.resize=resize;
        this.gen=0;
        this.live=host.options?.liveBars===true;
        this.levels=[0,0,0,0,0,0,0];
        this.card=new St.BoxLayout({style_class:'hx-media',visible:false,x_align:mid});
        root.add_child(this.card);
        this.cover=new St.Icon({icon_size:44,icon_name:'audio-x-generic-symbolic',style_class:'hx-cover',y_align:mid});
        this.card.add_child(this.cover);
        const words=new St.BoxLayout({vertical:true,style_class:'hx-track',y_align:mid});
        this.title=new St.Label({style_class:'hx-title'});
        this.by=new St.Label({style_class:'hx-sub'});
        words.add_child(this.title);
        words.add_child(this.by);
        this.card.add_child(words);
        this.bars=[];
        const viz=new St.BoxLayout({style_class:'hx-viz',y_align:mid});
        for (let i=0;i<7;i++) {
            const bar=new St.Widget({style_class:'hx-level',y_align:mid});
            bar.set_pivot_point(0.5,0.5);
            this.bars.push(bar);
            viz.add_child(bar);
        }
        const levels=new St.Button({child:viz,style_class:'hx-vizbtn',accessible_name:'Toggle output level meter'});
        levels.connect('clicked',()=>{
            this.live=!this.live;
            if (!this.live) this.stopMeter();
            else if (this.playing) this.startMeter();
        });
        this.card.add_child(levels);
        for (const [method,name] of [['Previous','skip-backward'],['PlayPause','playback-pause'],['Next','skip-forward']]) {
            const ico=new St.Icon({icon_name:'media-'+name+'-symbolic',icon_size:18});
            const b=new St.Button({style_class:'hx-control',child:ico,accessible_name:method,can_focus:true});
            b.connect('clicked',()=>{
                if (this.current) call(this.current,PATH,PLAYER,method,null,this.h.cancel,()=>this.queue());
            });
            this.card.add_child(b);
            this[method]=b;
        }
        const bus=Gio.DBus.session;
        const a=bus.signal_subscribe(null,PROPS,'PropertiesChanged',PATH,PLAYER,Gio.DBusSignalFlags.NONE,
            (_c,_s,_p,_i,_m,args)=>{
                const [,changes,removed]=args.deepUnpack();
                const keys=[...Object.keys(changes??{}),...(removed??[])];
                if (keys.some(k=>k!=='Position' && k!=='Volume')) this.queue();
            });
        const b=bus.signal_subscribe(DB,DB,'NameOwnerChanged','/org/freedesktop/DBus',null,Gio.DBusSignalFlags.NONE,
            (_c,_s,_p,_i,_m,args)=>{if(args.deepUnpack()[0].startsWith(PREFIX)) this.queue();});
        host.clean(()=>{bus.signal_unsubscribe(a);bus.signal_unsubscribe(b);this.stopMeter();});
        host.onEco=()=>this.animate();
        host.clean(()=>{host.onEco=null;});
        host.hook(this.card,'notify::mapped' ,()=>{
            if (!this.card.mapped) this.stopMeter();
            else if (this.playing && !this.animating) this.animate();
        });
        this.refresh();
    }
    queue() {
        if (this.pending) return;
        this.pending=true;
        this.h.later(140,()=>{this.pending=false;this.refresh();});
    }
    refresh() {
        const gen=++this.gen;
        call(DB,'/org/freedesktop/DBus',DB,'ListNames',null,this.h.cancel,names=>{
            if (this.gen!==gen) return;
            const list=(names??[]).filter(n=>n.startsWith(PREFIX)).slice(0,16);
            let todo=list.length;
            if (!todo) {this.show(null);return;}
            const players=[];
            for (const n of list) {
                call(n,PATH,PROPS,'GetAll',new GLib.Variant('(s)',[PLAYER]),this.h.cancel,props=>{
                    if (gen!==this.gen) return;
                    const status=unwrap(props?.PlaybackStatus);
                    if (status==='Playing' || (n===this.current && status==='Paused'))
                        players.push({name:n,playing:status==='Playing',props});
                    if (--todo===0) this.show(players.find(p=>p.playing && p.name===this.current) ??
                        players.find(p=>p.playing) ?? players[0]);
                });
            }
        });
    }
    show(p) {
        if(this.h.focus)p=null;
        if (p && !p.playing) {
            this.pausedAt ??= Date.now();
            const delay=12000-(Date.now()-this.pausedAt);
            if (delay<=0) p=null;
            else if (!this.pauseTimer) {
                this.pauseTimer=true;
                this.h.later(delay+50,()=>{this.pauseTimer=false;this.refresh();});
            }
        } else this.pausedAt=null;
        this.current=p?.name;
        this.playing=!!p?.playing;
        if (!this.playing) this.stopMeter();
        if (!p) {
            this.card.hide();
            this.art=null;
            this.resize();
            return;
        }
        const meta=unwrap(p.props.Metadata)??{};
        const value=k=>unwrap(meta[k]);
        const tidy=v=>String(v||'').replace(/[\x00-\x1f]/g,' ').trim().slice(0,120);
        this.title.text=tidy(value('xesam:title'))||'Now playing';
        const artists=value('xesam:artist');
        this.by.text=tidy(Array.isArray(artists)?artists.join(', '):artists)||tidy(value('xesam:album'))||
            this.current.slice(PREFIX.length).split('.')[0];
        this.PlayPause.child.icon_name=this.playing?'media-playback-pause-symbolic':'media-playback-start-symbolic';
        for (const [method,key] of [['Next','CanGoNext'],['Previous','CanGoPrevious'],['PlayPause',this.playing?'CanPause':'CanPlay']]) {
            const allowed=unwrap(p.props[key])!==false && unwrap(p.props.CanControl)!==false;
            this[method].reactive=allowed;
            this[method].opacity=allowed?255:90;
        }
        const art=value('mpris:artUrl')||'';
        if (this.art!==art) {
            this.art=art;
            this.card.set_style(null);
            this.cover.icon_name='audio-x-generic-symbolic';
            if (/^(file|https):\/\//.test(art) && art.length<4096)
                this.h.python('cover.py',[art],out=>{
                    if (this.art!==art || !out) return;
                    const [rgb,data]=out.split('|');
                    if(data && this.h.options?.artTint!==false && /^\d{1,3},\d{1,3},\d{1,3}$/.test(rgb)){
                        const c=rgb.split(',').map(Number);
                        this.card.set_style('background-color: rgba('+c.map(x=>Math.round(x*.19)).join(',')+',0.90); border-color: rgba('+rgb+',0.46);');
                    }
                    const bytes=new GLib.Bytes(GLib.base64_decode(data||out));
                    this.cover.gicon=Gio.BytesIcon.new(bytes);
                });
        }
        if (!this.card.visible) {
            this.card.show();
            this.card.opacity=0;
            this.card.translation_y=-10;
            this.card.ease({opacity:255,translation_y:0,duration:260,mode:Clutter.AnimationMode.EASE_OUT_QUAD});
        }
        this.resize();
        if (!this.animating) this.animate();
    }
    animate() {
        if(this.h.eco){
            if(this.animationTimer)this.h.forget(this.animationTimer);
            this.animationTimer=0;this.animating=false;this.stopMeter();
            this.bars.forEach((bar,i)=>{bar.remove_transition?.('scale-y');bar.scale_y=this.playing?[.25,.52,.34,.75,.43,.62,.28][i]:.16;});
            return;
        }
        const visible=this.card.mapped;
        this.animating=visible && this.playing;
        if (visible && this.playing && this.live && !this.meter) this.startMeter();
        if (!visible || !this.playing) this.stopMeter();
        if (visible) {
            const t=Date.now()/175;
            this.bars.forEach((bar,i)=>{
                const scale=this.meter?0.13+this.levels[i]/116:0.46+0.31*Math.sin(t+i*1.21)*Math.cos(i-t/2);
                bar.ease({scale_y:this.playing?scale:0.16,duration:135,mode:Clutter.AnimationMode.EASE_OUT_QUAD});
            });
        }
        if (this.animating && !this.animationTimer)this.animationTimer=this.h.later(155,()=>{
            this.animationTimer=0;this.animate();
        });
    }
    startMeter() {
        if (this.h.eco || this.meter || !this.card.mapped) return;
        const proc=Gio.Subprocess.new(['/usr/bin/python3','-I','-B',this.h.path+'/sound.py'],
            Gio.SubprocessFlags.STDOUT_PIPE|Gio.SubprocessFlags.STDERR_SILENCE);
        this.meter=proc;
        const stream=new Gio.DataInputStream({base_stream:proc.get_stdout_pipe()});
        const next=()=>stream.read_line_async(GLib.PRIORITY_DEFAULT,this.h.cancel,(_stream,res)=>{
            if (this.meter!==proc || this.h.cancel.is_cancelled()) return;
            let level=null;
            try {level=stream.read_line_finish_utf8(res)[0];} catch (_) {}
            if (level===null) {
                this.meter=null;
                this.live=false;
                Main.notify('Hexane Lunar','Output meter unavailable. Using animated bars.');
                return;
            }
            const bands=level.split(',').map(Number);
            if(bands.length===7 && bands.every(Number.isFinite))this.levels=bands;
            else {this.levels.shift();this.levels.push(Number(level)||0);}
            next();
        });
        next();
    }
    stopMeter() {
        this.meter?.force_exit();
        this.meter=null;
    }
}
