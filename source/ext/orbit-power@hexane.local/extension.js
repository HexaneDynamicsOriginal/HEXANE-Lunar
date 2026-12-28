import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import * as Volume from 'resource:///org/gnome/shell/ui/status/volume.js';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as MessageTray from 'resource:///org/gnome/shell/ui/messageTray.js';
import {Extension, InjectionManager} from 'resource:///org/gnome/shell/extensions/extension.js';

const BUS='org.freedesktop.UPower', PATH='/org/freedesktop/UPower';
const Power=Gio.DBusProxy.makeProxyWrapper('<node><interface name="org.freedesktop.UPower"><property name="OnBattery" type="b" access="read"/></interface></node>');
const Battery=Gio.DBusProxy.makeProxyWrapper('<node><interface name="org.freedesktop.UPower.Device"><property name="Percentage" type="d" access="read"/><property name="State" type="u" access="read"/><property name="TimeToFull" type="x" access="read"/><property name="TimeToEmpty" type="x" access="read"/><property name="IsPresent" type="b" access="read"/></interface></node>');
const clean=s=>String(s??'').replace(/<\/?(b|i|u)>/gi,'').replace(/\s+/g,' ').trim().replace(/[.!]+$/,'').toLowerCase();
function routine(title,body,urgent) {
    if (urgent) return false;
    const t=clean(title), b=clean(body);
    const all=t+' '+b;
    if (/low|critical|warning|fail|slow|not charg|fully|limit|health|error|remaining battery is|disconnect(ed)? device|phone|mouse|headset|keyboard|bluetooth|usb|temperature|hot|weak|insufficient|fault|problem|suspend|shutdown|minutes? left/.test(all)) return false;
    const event=/^(?:(?:ac |laptop |battery |power |ac power )?(?:adapter |cable |charger |supply )?(?:is |now )?(?:plugged in|unplugged|charging|on battery power)|(?:ac power|ac adapter|power adapter|power supply|power cable|charger|charging cable|external power|power) (?:is )?(?:connected|disconnected)|(?:running |now )?on (?:battery|ac power)|charging started|battery is now charging)(?:\s*[-·:–—(]?\s*\d{1,3}%\)?)?$/;
    return (event.test(t) && (!b || event.test(b) || /^(?:battery(?: level)?[: ]+)?\d{1,3}%$/.test(b))) ||
        (/^(?:power|battery|power manager|power settings|power supply|battery status)$/.test(t)&&event.test(b));
}
function description(plug,level,state) {
    if (!plug) return 'On battery';
    if (state===4 || level===100) return 'Fully charged';
    if (state===1) return 'Charging';
    return 'Plugged in';
}
const MP='/org/mpris/MediaPlayer2',IF='org.mpris.MediaPlayer2.Player';
const PREFIX='org.mpris.MediaPlayer2.',DB='org.freedesktop.DBus',PROPS=DB+'.Properties';
const unpack=x=>x?.deepUnpack?.()??x;
const text=(v,n=72)=>String(unpack(v)??'').replace(/[\x00-\x1f\x7f]/g,' ').trim().slice(0,n);
function clock(us){
    const s=Math.floor(Math.max(0,us)/1e6);
    return Math.floor(s/60)+':'+String(s%60).padStart(2,'0');
}
class PlayerIsland {
    constructor(host){
        this.h=host;this.cancel=new Gio.Cancellable();this.seq=0;this.mode=0;
        this.players=[];this.buttons={};this.artKey='';this.active=null;
    }
    start(){
        const h=this.h,bus=Gio.DBus.session;
        this.build();
        h._hook(h._settings,'changed::player',()=>{
            if(!h._settings.get_boolean('player')){this.active=null;this.players=[];this.seq++;this.hide(true);}
            else this.queue();
        });
        h._hook(h._settings,'changed::announce',()=>{if(this.mode===1&&!this.pinned&&!h._settings.get_boolean('announce'))this.hide();});
        const listen=(sender,iface,signal,path,arg,cb)=>{
            const id=bus.signal_subscribe(sender,iface,signal,path,arg,Gio.DBusSignalFlags.NONE,
                (_b,_s,_p,_i,_n,args)=>{if(!this.cancel.is_cancelled())cb(args.deepUnpack());});
            h._subscriptions.push([bus,id]);
        };
        listen(DB,DB,'NameOwnerChanged','/org/freedesktop/DBus',null,([name])=>{
            if(name.startsWith(PREFIX))this.queue();
        });
        listen(null,PROPS,'PropertiesChanged',MP,IF,([,v,gone])=>{
            if([...Object.keys(v??{}),...(gone??[])].some(k=>!['Volume','Position'].includes(k)))this.queue();
        });
        listen(null,IF,'Seeked',MP,null,()=>{if(this.mode===2)this.queue();});
        for(const [o,s] of [[Main.overview,'showing'],[Main.layoutManager,'monitors-changed'],[Main.sessionMode,'updated']])
            h._hook(o,s,()=>this.hide(true));
        h._hook(global.display,'in-fullscreen-changed',()=>{if(this.mode)this.hide(true);});
        h._hook(global.stage,'captured-event',(_s,e)=>{
            if(!this.mode)return Clutter.EVENT_PROPAGATE;
            const type=e.type();
            if(type===Clutter.EventType.KEY_PRESS&&e.get_key_symbol()===Clutter.KEY_Escape){
                this.hide();return Clutter.EVENT_STOP;
            }
            if(type===Clutter.EventType.BUTTON_PRESS||type===Clutter.EventType.TOUCH_BEGIN){
                const a=global.stage.get_event_actor(e);
                if(!this.pinned&&(!a||!this.root.contains(a))&&(!a||!this.h._wrap.contains(a)))this.hide();
            }
            return Clutter.EVENT_PROPAGATE;
        });
        h._try('media shortcut',()=>{
            this.action=global.display.grab_accelerator('<Super><Shift>m',Meta.KeyBindingFlags.NONE);
            if(!this.action)return;
            Main.wm.allowKeybinding(Meta.external_binding_name_for_action(this.action),Shell.ActionMode.NORMAL);
            h._hook(global.display,'accelerator-activated',(_d,id)=>{
                if(id!==this.action||this.blocked())return;
                if(this.mode===2)this.hide();else this.expand();
            });
        });
        this.refresh();
    }
    blocked(){
        return this.cancel.is_cancelled()||!this.h._settings.get_boolean('player')||this.h._blocked()||
            Main.extensionManager?.lookup('lunar@hexane.local')?.stateObj?._session?.focus||
            this.h._tile?._snapshot?.active;
    }
    call(name,iface,method,args,cb){
        Gio.DBus.session.call(name,iface===DB?'/org/freedesktop/DBus':MP,iface,method,args,
            null,Gio.DBusCallFlags.NO_AUTO_START,1500,this.cancel,(conn,res)=>{
                let out=null;
                try{out=conn.call_finish(res).deepUnpack();}catch(_){}
                if(!this.cancel.is_cancelled())cb(out);
            });
    }
    queue(){
        if(this.h._jobs.has('mediaQuery'))return;
        this.h._later('mediaQuery',140,()=>this.refresh());
    }
    refresh(){
        if(!this.h._settings.get_boolean('player'))return;
        const seq=++this.seq;
        this.call(DB,DB,'ListNames',null,r=>{
            if(seq!==this.seq||!r)return;
            const names=r[0].filter(x=>x.startsWith(PREFIX)).sort().slice(0,12);
            let count=names.length;
            if(!count)return this.accept([]);
            const players=[];
            for(const name of names)this.call(name,PROPS,'GetAll',new GLib.Variant('(s)',[IF]),reply=>{
                if(seq!==this.seq)return;
                const p=reply?.[0],state=unpack(p?.PlaybackStatus);
                if(state==='Playing'||state==='Paused'){
                    const m=unpack(p.Metadata)??{},by=unpack(m['xesam:artist']);
                    const title=text(m['xesam:title'])||name.slice(PREFIX.length).split('.')[0];
                    const artist=text(Array.isArray(by)?by.join(', '):by)||text(m['xesam:album'])||name.slice(PREFIX.length).split('.')[0];
                    players.push({name,title,artist,playing:state==='Playing',p,
                        id:JSON.stringify([name,title,artist,text(m['mpris:trackid'],256)]),
                        uri:text(m['mpris:artUrl'],2048),duration:Number(unpack(m['mpris:length']))||0,
                        pos:Number(unpack(p.Position)),rate:Number(unpack(p.Rate))||1,time:GLib.get_monotonic_time()});
                }
                if(--count===0)this.accept(players.sort((a,b)=>a.name.localeCompare(b.name)));
            });
        });
    }
    accept(list){
        const old=this.active;
        this.players=list;
        const current=list.find(p=>p.name===old?.name);
        const selected=(this.mode===2||this.pinned)&&current?current:current?.playing?current:list.find(p=>p.playing)??current??list[0];
        this.active=selected;
        if(this.blocked()||!selected){this.hide(true);return;}
        if(this.mode===2||this.pinned){this.render();return;}
        if(this.h._settings.get_boolean('announce')&&selected.playing&&old?.id!==selected.id&&!Main.layoutManager.primaryMonitor.inFullscreen&&
           !this.h._desk?.visible&&!this.h._wrap.visible&&!Main.panel?.statusArea?.quickSettings?.menu?.isOpen)
            this.show(1);
        else if(this.mode===1){
            if(!selected.playing)this.hide();else this.render();
        }
    }
    build(){
        const mid=Clutter.ActorAlign.CENTER,bin=()=>new Clutter.BinLayout();
        const root=this.root=new St.Widget({layout_manager:bin(),visible:false,reactive:true,track_hover:true});
        this.back=new St.Widget({style_class:'hx3-surface',x_expand:true,y_expand:true});
        this.back.set_pivot_point(.5,0);root.add_child(this.back);
        const icon=(name,size)=>new St.Icon({icon_name:name,icon_size:size,y_align:mid});
        const label=(cls)=>new St.Label({style_class:cls,y_align:mid});
        const box=(cls,v=false)=>new St.BoxLayout({style_class:cls,vertical:v,y_align:mid});
        const button=(row,child,title,fn,cls='hx3-key')=>{
            const b=new St.Button({style_class:cls,child,accessible_name:title,can_focus:true,y_align:mid});
            b.connect('clicked',()=>{if(!this.blocked())fn();});
            row.add_child(b);return b;
        };
        const mini=box('hx3-mini');
        this.shortIcon=icon('audio-x-generic-symbolic',17);mini.add_child(this.shortIcon);
        this.short=label('hx3-short');mini.add_child(this.short);
        mini.add_child(icon('pan-down-symbolic',15));
        this.pill=button(root,mini,'Expand media controls',()=>this.expand(),'hx3-pill');
        const card=this.card=box('hx3-card',true);root.add_child(card);
        const top=box('hx3-row');card.add_child(top);
        this.art=icon('audio-x-generic-symbolic',44);top.add_child(this.art);
        const words=box('hx3-words',true);words.x_expand=true;top.add_child(words);
        this.title=label('hx3-title');this.by=label('hx3-by');words.add_child(this.title);words.add_child(this.by);
        this.cycle=button(top,icon('media-playlist-repeat-symbolic',16),'Switch player',()=>{
            const n=this.players.indexOf(this.active);
            this.active=this.players[(n+1)%this.players.length];this.render();this.arm();
        });
        button(top,icon('go-up-symbolic',16),'Pin compact player',()=>{
            this.pinned=true;this.show(1);
        });
        button(top,icon('window-close-symbolic',15),'Dismiss',()=>this.hide());
        const time=box('hx3-time');card.add_child(time);
        this.elapsed=label('hx3-stamp');this.total=label('hx3-stamp');time.add_child(this.elapsed);
        const track=new St.Widget({layout_manager:bin(),height:18,x_expand:true,y_align:mid,reactive:true});
        const trough=new St.Widget({layout_manager:bin(),style_class:'hx3-track',height:6,x_expand:true,y_align:mid});
        track.add_child(trough);
        track.connect('button-press-event',(_w,e)=>{
            if(e.get_button()!==1)return Clutter.EVENT_PROPAGATE;
            const [x]=e.get_coords(),[left]=track.get_transformed_position(),[width]=track.get_transformed_size();
            if(width>0)this.seekTo((x-left)/width);
            return Clutter.EVENT_STOP;
        });
        this.fill=new St.Widget({style_class:'hx3-progress',x_expand:true,y_expand:true});
        this.fill.set_pivot_point(0,.5);trough.add_child(this.fill);time.add_child(track);time.add_child(this.total);
        const keys=box('hx3-keys');keys.x_align=mid;card.add_child(keys);
        for(const [key,name,desc] of [['Previous','skip-backward','Previous'],['back',null,'Back ten seconds'],
            ['PlayPause','playback-start','Play or pause'],['forward',null,'Forward ten seconds'],['Next','skip-forward','Next']]){
            const primary=key==='PlayPause';
            const child=name?icon('media-'+name+'-symbolic',primary?21:17):new St.Label({text:key==='back'?'−10':'+10',style_class:'hx3-seek'});
            if(primary)this.play=child;
            this.buttons[key]=button(keys,child,desc,()=>this.control(key),primary?'hx3-play':'hx3-key');
        }
        root.connect('enter-event',()=>{this.h._stop('mediaDismiss');return Clutter.EVENT_PROPAGATE;});
        root.connect('leave-event',()=>{this.arm();return Clutter.EVENT_PROPAGATE;});
        Main.layoutManager.addTopChrome(root,{affectsInputRegion:true,affectsStruts:false,trackFullscreen:false});
    }
    seekTo(f){
        const a=this.active;
        if(!a||this.mode!==2||this.blocked()||!this.h._settings.get_boolean('seekbar')||
           !this.buttons.forward.reactive||!Number.isFinite(f)||!Number.isFinite(a.duration)||a.duration<=0||!Number.isFinite(a.pos))return;
        const to=Math.round(Math.min(1,Math.max(0,f))*(a.duration-1));
        const now=GLib.get_monotonic_time();
        const cur=Math.min(a.duration,a.pos+(a.playing?(now-a.time)*a.rate:0));
        const delta=Math.round(to-cur);
        if(!Number.isSafeInteger(delta))return;
        this.arm();
        this.call(a.name,IF,'Seek',new GLib.Variant('(x)',[delta]),()=>this.queue());
    }
    control(key){
        const a=this.active;if(!a||!this.buttons[key]?.reactive)return;
        const seek=key==='back'||key==='forward';
        this.arm();
        this.call(a.name,IF,seek?'Seek':key,seek?new GLib.Variant('(x)',[key==='back'?-10000000:10000000]):null,()=>this.queue());
    }
    render(){
        const a=this.active;if(!a)return;
        this.short.text=(this.pinned?(a.playing?'▶  ':'Ⅱ  '):'')+a.title;
        this.shortIcon.icon_name=this.pinned?'go-up-symbolic':'audio-x-generic-symbolic';
        if(this.mode!==2)return;
        this.title.text=a.title;this.by.text=a.artist;
        this.cycle.visible=this.players.length>1;
        this.play.icon_name='media-playback-'+(a.playing?'pause':'start')+'-symbolic';
        this.buttons.PlayPause.accessible_name=a.playing?'Pause':'Play';
        const can=k=>unpack(a.p.CanControl)!==false&&unpack(a.p[k])!==false;
        for(const [key,b] of Object.entries(this.buttons)){
            const allow=key==='PlayPause'?can(a.playing?'CanPause':'CanPlay'):
                key==='Previous'||key==='Next'?can('CanGo'+key):can('CanSeek')&&unpack(a.p.CanSeek)===true;
            b.reactive=b.can_focus=allow;b.opacity=allow?255:76;
        }
        this.tick();this.cover(a.uri);
    }
    cover(uri){
        if(uri===this.artKey)return;
        this.artKey=uri;this.art.icon_name='audio-x-generic-symbolic';
        // Reuse Lunar's allowlisted, size-limited cover helper.
        const lunar=Main.extensionManager?.lookup('lunar@hexane.local')?.stateObj?._session;
        if(!uri||!lunar?.python)return;
        lunar.python('cover.py',[uri],raw=>{
            if(!raw||this.cancel.is_cancelled()||this.artKey!==uri||this.mode!==2)return;
            const data=raw.split('|').pop();
            if(data)this.art.gicon=Gio.BytesIcon.new(new GLib.Bytes(GLib.base64_decode(data)));
        });
    }
    tick(){
        this.h._stop('mediaTick');
        if(this.mode!==2||!this.active)return;
        if(this.blocked()){this.hide(true);return;}
        const a=this.active;
        const known=Number.isFinite(a.pos)&&a.pos>=0;
        let pos=a.pos+(a.playing?(GLib.get_monotonic_time()-a.time)*a.rate:0);
        if(a.duration>0)pos=Math.min(a.duration,pos);
        this.elapsed.text=known?clock(pos):'—';
        this.total.text=a.duration>0?clock(a.duration):'—';
        this.fill.scale_x=known&&a.duration>0?Math.max(0,Math.min(1,pos/a.duration)):0;
        if(a.playing)this.h._later('mediaTick',1000,()=>this.tick());
    }
    expand(){
        if(this.blocked())return;
        if(!this.active){this.h._event('player','audio-x-generic-symbolic','No active media');this.queue();return;}
        this.h._deskClose();this.pinned=false;
        if(this.h._wrap.visible)this.h._hide();
        this.show(2);this.queue();
    }
    arm(){
        this.h._stop('mediaDismiss');
        if(this.mode&&!this.pinned&&!this.root?.hover)this.h._later('mediaDismiss',this.mode===1?3400:8500,()=>this.hide());
    }
    show(mode){
        const m=Main.layoutManager.primaryMonitor,r=this.root;
        const prev=this.mode;this.mode=mode;this.h._stop('mediaTick');
        this.h._stop('mediaOut');
        const big=mode===2;
        const w=Math.min(m.width-22,big?404:286),h=big?174:44;
        for(const a of [r,this.card,this.back,this.pill])a.remove_all_transitions();
        r.set_size(w,h);r.set_position(Math.round(m.x+(m.width-w)/2),m.y+10);
        this.card.visible=big;this.pill.visible=!big;
        this.short.width=w-92;
        this.render();
        const animate=this.h._prefs.get_boolean('enable-animations');
        const content=big?this.card:this.pill;
        r.opacity=255;r.translation_y=0;this.back.scale_x=this.back.scale_y=1;content.opacity=255;
        r.show();this.h._place();
        if(animate){
            const mode=Clutter.AnimationMode.EASE_OUT_CUBIC;
            r.translation_y=prev?0:-58;
            this.back.scale_x=prev?(big ? .71:1.41):.69;this.back.scale_y=big ? .26 : prev===2?3.95:1;
            content.opacity=0;
            r.ease({translation_y:0,duration:260,mode});
            this.back.ease({scale_x:1,scale_y:1,duration:265,mode});
            content.ease({opacity:255,delay:105,duration:150,mode});
        }
        this.arm();
    }
    hide(now=false){
        for(const k of ['mediaTick','mediaDismiss','mediaOut'])this.h._stop(k);
        this.pinned=false;this.mode=0;this.h._place();
        this.artKey='';
        if(!this.root)return;
        const r=this.root;r.remove_all_transitions();
        if(now||!r.visible||!this.h._prefs.get_boolean('enable-animations')){r.hide();return;}
        r.ease({opacity:0,translation_y:-18,duration:165,mode:Clutter.AnimationMode.EASE_IN_QUAD});
        this.h._later('mediaOut',185,()=>r.hide());
    }
    destroy(){
        this.cancel.cancel();
        if(this.action){global.display.ungrab_accelerator(this.action);this.action=0;}
        if(this.root){Main.layoutManager.removeChrome(this.root);this.root.destroy();this.root=null;}
    }
}

export default class Orbit extends Extension {
    enable() {
        this._signals=[];this._jobs=new Map();this._gen={};
        this._previous=null;this._shown=null;this._key=null;this._plug=null;this._last=-Infinity;
        this._inject=new InjectionManager();
        const gen=this._gen;
        this._prefs=new Gio.Settings({schema_id:'org.gnome.desktop.interface'});
        this._create();
        this._hook(Main.layoutManager,'monitors-changed',()=>this._hide());
        this._hook(Main.sessionMode,'updated',()=>{if(this._blocked())this._hide();});
        this._hook(Main.overview,'showing',()=>this._hide());
        this._settings=this.getSettings('org.gnome.shell.extensions.hexane-orbit');
        this._hook(this._settings,'changed::preview',()=>{
            if(this._blocked())return;
            this._shown=null;
            const k=this._settings.get_string('preview').split(':')[0];
            if(k==='dashboard')this._dashboard();
            else if(k==='tones')this._tone('soft',true);
            else if(k==='phone-low')this._event(k,'phone-symbolic','Phone battery low','#ffd483',18);
            else if(k==='player')this._player?.expand();
            else if(k==='volume'||k==='brightness')this._osd({to_string:()=>k==='volume'?'audio-volume-medium-symbolic':'display-brightness-symbolic'},.62,1);
            else if(k==='caps')this._caps(true);
            else if(k==='microphone')this._micEvent(true);
            else if(k==='synapse')this._event(k,'phone-symbolic','Phone connected','#7ce5b5');
            else if(k==='bluetooth')this._event(k,'bluetooth-active-symbolic','Headphones · Connected · 84%','#91c7ff');
            else if(k==='study')this._event(k,'security-high-symbolic','Study Shield active');
            else if(k==='transfers')this._event(k,'go-up-symbolic','Sending','#89e4cc',73);
            else this._show(true,67,1);
        });
        this._hook(this._settings,'changed::active',()=>{if (this._kind==='active'&&!this._settings.get_boolean('active'))this._hide();});
        this._extras();this._sources();this._setup4();
        this._filters();
        this._try('media island',()=>{
            this._player=new PlayerIsland(this);
            this._player.start();
        });
        this._hook(this._settings,'changed',(_s,k)=>{
            if(this._kind===k && !this._settings.get_boolean(k))this._hide();
        });
        const ready=(obj,error,isPower)=>{
            if(this._gen!==gen)return;
            if(error){console.warn('Orbit power service unavailable: '+error.message);return;}
            if(isPower)this._power=obj;else this._battery=obj;
            this._hook(obj,'g-properties-changed',()=>this._change());
            this._hook(obj,'notify::g-name-owner',()=>{this._previous=null;this._change();});
            this._change();
        };
        new Battery(Gio.DBus.system,BUS,PATH+'/devices/DisplayDevice',(o,e)=>ready(o,e,false));
        new Power(Gio.DBus.system,BUS,PATH,(o,e)=>ready(o,e,true));
    }
    _hook(obj,name,fn,optional=false){
        try{this._signals.push([obj,obj.connect(name,fn)]);}catch(e){if(!optional)throw e;}
    }
    _stop(name){
        const id=this._jobs.get(name);
        if(id)GLib.Source.remove(id);
        this._jobs.delete(name);
    }
    _later(name,ms,fn){
        this._stop(name);
        this._jobs.set(name,GLib.timeout_add(GLib.PRIORITY_DEFAULT,ms,()=>{
            this._jobs.delete(name);fn();return GLib.SOURCE_REMOVE;
        }));
    }
    _blocked(){
        return Main.sessionMode.isLocked||Main.sessionMode.isGreeter||Main.overview.visible||!Main.layoutManager.primaryMonitor;
    }
    _allowed(){return this._settings.get_boolean('active')&&!this._blocked();}
    _change(){
        if (!this._power || !this._battery) return;
        const b=this._battery, on=this._power.OnBattery;
        if(typeof on!=='boolean'||!b.IsPresent||!Number.isFinite(b.Percentage)){this._previous=null;return;}
        if(this._previous===null){this._previous=on;return;}
        if(this._previous!==on){
            this._previous=on;
            if (!this._allowed())return;
            this._last=GLib.get_monotonic_time();
            this._later('cable',230,()=>{
                if(!this._allowed()||!b.IsPresent||this._power.OnBattery!==on)return;
                if(this._shown===on && this._wrap.visible)return;
                this._shown=on;this._show(!on,b.Percentage,b.State);if(!on)this._tone('soft');
            });
        }else if(this._shown===on && this._wrap.visible && !this._jobs.has('cable')){
            // Coalesce power telemetry bursts, especially while the pill enters.
            this._later('telemetry',135,()=>{
                if(this._shown===on && this._power.OnBattery===on && this._wrap.visible && b.IsPresent && Number.isFinite(b.Percentage))
                    this._update(!on,b.Percentage,b.State,false);
            });
        }
    }
    _enabled(k){return !this._blocked()&&this._settings.get_boolean(k);}
    _event(kind,icon,title,color='#c8daff',level=null,ms=2050,ratio=null){
        if(!this._enabled(kind))return false;
        if(kind==='dashboard'){
            this._stop('resume');this._resume=null;
        }
        const now=GLib.get_monotonic_time();
        if(kind==='transfers'&&this._kind!=='transfers'&&this._wrap.visible&&now-this._lastEvent<(this._kind==='dashboard'?3800000:1250000)){
            this._resume=[kind,icon,title,color,level,ms,ratio];
            if(!this._jobs.has('resume'))this._later('resume',1320,()=>{
                const a=this._resume;this._resume=null;if(a)this._event(...a);
            });
            return true;
        }
        if(kind!=='transfers')this._lastEvent=now;
        else{this._stop('resume');this._resume=null;}
        this._shown=null;
        this._show(false,0,0,{kind,icon,title,color,level,ms,ratio});
        return true;
    }
    _osd(icon,level,max,slider=false){
        const name=String(icon?.get_names?.()?.[0]??icon?.to_string?.()??'').toLowerCase();
        const muted=name.includes('muted');
        if(/microphone-sensitivity|microphone-mute|audio-input-microphone/.test(name))return this._micEvent(muted);
        if(/caps-?lock/.test(name)&&this._keys)return this._caps(this._keys.get_caps_lock_state());
        const light=/display-brightness|video-display-brightness/.test(name);
        if(!light&&!/audio-volume/.test(name))return false;
        if(!Number.isFinite(level)&&!muted)return false;
        if(!slider)this._osdTimes[light?'brightness':'volume']=GLib.get_monotonic_time();
        const value=muted?0:Math.max(0,level);
        if(value>2)return false;
        return this._event(light?'brightness':'volume',light?'display-brightness-symbolic':
            muted?'audio-volume-muted-symbolic':value>.65?'audio-volume-high-symbolic':value>.3?'audio-volume-medium-symbolic':'audio-volume-low-symbolic',
            muted?'Muted':light?'Brightness':'Volume',light?'#ffda89':'#bbd6ff',
            Math.round(value*100),1250,Math.min(1,value/Math.max(1,Number.isFinite(max)?max:1)));
    }
    _micEvent(muted){
        return this._event('microphone',muted?'microphone-sensitivity-muted-symbolic':'microphone-sensitivity-high-symbolic',
            muted?'Microphone muted':'Microphone on',muted?'#ff8496':'#81edb5',null,1450);
    }
    _caps(on){
        return this._event('caps','input-keyboard-symbolic',on?'Caps Lock on':'Caps Lock off',on?'#f6d690':'#c9d6e9',null,1200);
    }
    _try(label,fn){
        try{fn();}catch(e){console.warn('Orbit '+label+': '+e.message);}
    }
    _tone(name,preview=false){
        if(!this._settings.get_boolean('tones')||this._blocked())return;
        if(!preview&&(Main.layoutManager.primaryMonitor.inFullscreen||this._tile?._snapshot?.active||this._player?.active?.playing))return;
        this._try('tones',()=>{
            if(!preview&&!new Gio.Settings({schema_id:'org.gnome.desktop.sound'}).get_boolean('event-sounds'))return;
            const file=Gio.File.new_for_path(this.path+'/'+name+'.wav');
            global.display.get_sound_player().play_from_file(file,'Lunar '+name,null);
        });
    }
    _extras(){
        this._sent=false;this._transfer=null;this._warning=0;
        this._try('welcome',()=>{
            const once=GLib.build_filenamev([GLib.get_user_runtime_dir(),'hexane-orbit-'+(GLib.getenv('XDG_SESSION_ID')||'session')]);
            if(!GLib.file_test(once,GLib.FileTest.EXISTS)){
                GLib.file_set_contents(once,'ok');
                this._later('startSound',2200,()=>this._tone('welcome'));
            }
        });
        this._try('reveal',()=>{
            const shield=Main.screenShield;
            if(!shield?.connect)return;
            const reveal=()=>{
                if(shield.active||shield.locked||this._blocked()||!this._settings.get_boolean('reveal')||!this._prefs.get_boolean('enable-animations'))return;
                const m=Main.layoutManager.primaryMonitor;
                this._veil?.destroy();
                const veil=this._veil=new St.Widget({reactive:false,x:m.x,y:m.y,width:m.width,height:m.height,
                    style:'background-color: rgb(6,9,17);',opacity:95});
                Main.uiGroup.add_child(veil);
                veil.ease({opacity:0,duration:355,mode:Clutter.AnimationMode.EASE_OUT_CUBIC});
                this._later('clearVeil',410,()=>{veil.destroy();this._veil=null;});
            };
            this._hook(shield,'active-changed',()=>{if(!shield.active)this._later('reveal',45,reveal);});
        });
        this._try('workspaces',()=>{
            this._hook(global.window_manager,'map',(_wm,actor)=>{
                if(!this._settings.get_boolean('spaces')||this._blocked()||this._tile?._snapshot?.active)return;
                const w=actor?.meta_window;
                if(!w||w.get_window_type()!==Meta.WindowType.NORMAL||w.get_transient_for()||w.is_on_all_workspaces())return;
                if(!/^(spotify|vlc|org\.videolan\.vlc|rhythmbox|org\.gnome\.rhythmbox3|mpv|celluloid|io\.github\.celluloid_player\.celluloid)$/i.test(w.get_wm_class()??''))return;
                this._later('workspace'+w.get_stable_sequence(),240,()=>this._try('media workspace',()=>{
                    if(!this._settings.get_boolean('spaces')||this._blocked()||this._tile?._snapshot?.active||w.get_compositor_private()!==actor||w.is_fullscreen()||w.minimized)return;
                    const mgr=global.workspace_manager,src=w.get_workspace();
                    if(!src||src!==mgr.get_active_workspace()||w.get_monitor()!==Main.layoutManager.primaryIndex)return;
                    const list=Array.from({length:mgr.n_workspaces},(_,i)=>mgr.get_workspace_by_index(i));
                    if(!list.includes(this._listening)||!this._listening?.list_windows().some(v=>!v.skip_taskbar&&!v.is_on_all_workspaces()))this._listening=null;
                    if(this._listening===src)return;
                    if(!this._listening){
                        if(!src.list_windows().some(v=>v!==w&&!v.skip_taskbar&&!v.is_on_all_workspaces())){this._listening=src;return;}
                        this._listening=list.find(v=>v!==src&&!v.list_windows().some(a=>!a.skip_taskbar&&!a.is_on_all_workspaces()));
                    }
                    if(!this._listening)return;
                    const active=global.display.focus_window===w;
                    w.change_workspace(this._listening);
                    if(active)this._listening.activate_with_focus(w,global.get_current_time());
                }));
            });
        });
        this._try('frost',()=>{
            const menu=Main.panel.statusArea.quickSettings.menu;
            const box=menu._boxPointer;
            if(!box)return;
            const sync=()=>{
                const eco=Main.extensionManager.lookup('lunar@hexane.local')?.stateObj?._session?.eco;
                const active=this._settings.get_boolean('frost')&&menu.isOpen&&!this._blocked()&&
                    menu.actor.has_style_class_name('hx-glass')&&!eco;
                if(active)box.add_style_class_name('hx-orbit-frost');
                else box.remove_style_class_name('hx-orbit-frost');
            };
            this._clearFrost=()=>box.remove_style_class_name('hx-orbit-frost');
            this._hook(menu,'open-state-changed',sync);
            this._hook(menu.actor,'notify::style-class',sync);
            this._hook(this._settings,'changed::frost',sync);
        });
    }
    _phoneReading(p,next,changed){
        const n=p.Battery;
        if(!next){this._warning=0;this._transfer=null;this._stop('transferPulse');return;}
        if(!Number.isInteger(n)||n<0||n>100)return;
        if(p.Charging||n>23){this._warning=0;return;}
        const warning=n<=5?3:n<=10?2:n<=20?1:0;
        if(warning<=this._warning||this._blocked()||!this._settings.get_boolean('phone-low'))return;
        this._warning=warning;
        if(changed)return;
        this._event('phone-low','phone-symbolic','Phone battery low',warning>1?'#ff92a0':'#ffd483',n,3400);
    }
    _progress(m){
        if(!m||Number(m[2])>=100){this._transfer=null;this._stop('transferPulse');return;}
        this._transfer=[m[1],Number(m[2]),GLib.get_monotonic_time()];
        if(this._jobs.has('transferPulse'))return;
        const update=()=>{
            const t=this._transfer;
            if(!t||this._blocked()||!this._settings.get_boolean('transfers')||GLib.get_monotonic_time()-t[2]>12000000){this._transfer=null;return;}
            if(!this._player?.mode&&(!this._wrap.visible||this._kind==='transfers'))
                this._event('transfers',t[0]==='Sending'?'go-up-symbolic':'go-down-symbolic',t[0],'#89e4cc',t[1],4200);
            this._later('transferPulse',2900,update);
        };
        this._later('transferPulse',2900,update);
    }
    _sources(){
        const gen=this._gen;
        this._subscriptions=[];this._lastEvent=-Infinity;this._kind=null;this._leaving=false;this._resume=null;
        this._osdTimes={};
        const levelChange=(kind,icon,v,max=1)=>{
            this._later('slider'+kind,55,()=>{
                if(GLib.get_monotonic_time()-(this._osdTimes[kind]??-Infinity)<180000)return;
                this._osd({to_string:()=>icon},v,max,true);
            });
        };
        this._try('volume slider',()=>{
            const q=Main.panel?.statusArea?.quickSettings;
            const mixer=q?._volumeOutput?._control??q?._volumeInput?._control??Volume.getMixerControl?.();
            if(!mixer?.get_default_sink)return;
            const bind=()=>{
                this._sinkOff?.();this._sinkOff=null;
                const sink=mixer.get_default_sink();if(!sink)return;
                const update=()=>{
                    const norm=mixer.get_vol_max_norm();
                    if(norm>0)levelChange('volume',sink.is_muted?'audio-volume-muted-symbolic':'audio-volume-high-symbolic',sink.volume/norm);
                };
                const ids=['notify::volume','notify::is-muted'].map(k=>sink.connect(k,update));
                this._sinkOff=()=>ids.forEach(id=>sink.disconnect(id));
            };
            this._hook(mixer,'default-sink-changed',bind);bind();
        });
        this._try('brightness slider',()=>{
            const conn=Gio.DBus.session,iface='org.gnome.SettingsDaemon.Power.Screen';
            const id=conn.signal_subscribe('org.gnome.SettingsDaemon.Power','org.freedesktop.DBus.Properties','PropertiesChanged',
                '/org/gnome/SettingsDaemon/Power',iface,Gio.DBusSignalFlags.NONE,(_b,_s,_p,_i,_n,v)=>{
                    const value=v.deepUnpack()[1].Brightness?.deepUnpack();
                    if(Number.isFinite(value)&&value>=0&&value<=100)levelChange('brightness','display-brightness-symbolic',value/100);
                });
            this._subscriptions.push([conn,id]);
        });
        this._try('keyboard',()=>{
            const seat=global.backend?.get_default_seat?.()??Clutter.get_default_backend().get_default_seat();
            const keys=this._keys=seat.get_keymap();
            let prev=keys.get_caps_lock_state();
            this._hook(keys,'state-changed',()=>{
                const on=keys.get_caps_lock_state();
                if(on!==prev){prev=on;this._caps(on);}
            });
        });
        this._try('microphone',()=>{
            const q=Main.panel?.statusArea?.quickSettings;
            const ctl=q?._volumeInput?._control??q?._volumeOutput?._control??Volume.getMixerControl?.();
            if(!ctl?.get_default_source)return;
            const bind=()=>{
                this._micOff?.();this._micOff=null;
                const mic=ctl.get_default_source();if(!mic)return;
                let prev=mic.is_muted;
                const id=mic.connect('notify::is-muted',()=>{
                    if(this._gen!==gen||mic.is_muted===prev)return;
                    prev=mic.is_muted;this._micEvent(prev);
                });
                this._micOff=()=>mic.disconnect(id);
            };
            this._hook(ctl,'default-source-changed',bind);bind();
        });
        this._try('study',()=>{
            const manager=Main.extensionManager;
            const bind=()=>{
                const tile=manager.lookup('study-shield-entry@hexane.local')?.stateObj?._indicator?.quickSettingsItems?.[0];
                if(this._tile===tile)return;
                this._tileOff?.();this._tileOff=null;this._tile=tile;
                if(!tile)return;
                let last=tile._snapshot?.active;
                const id=tile.connect('notify::subtitle',()=>{
                    const active=tile._snapshot?.active;
                    if(active)this._player?.hide(true);
                    if(typeof active!=='boolean')return;
                    if(typeof last==='boolean'&&active!==last)
                        this._event('study','security-high-symbolic',active?'Study Shield active':'Study Shield off',active?'#acd1ff':'#b8c4da');
                    last=active;
                });
                const dead=tile.connect('destroy',()=>{this._tile=null;this._tileOff=null;});
                this._tileOff=()=>{tile.disconnect(id);tile.disconnect(dead);};
            };
            this._hook(manager,'extension-state-changed',()=>this._later('tile',180,bind));bind();
        });
        this._try('synapse',()=>{
            const bus='com.hexane.Synapse1';
            const Proxy=Gio.DBusProxy.makeProxyWrapper('<node><interface name="com.hexane.Synapse1"><property name="Connected" type="b" access="read"/><property name="Activity" type="s" access="read"/><property name="Battery" type="i" access="read"/><property name="Charging" type="b" access="read"/></interface></node>');
            new Proxy(Gio.DBus.session,bus,'/com/hexane/Synapse1',(p,e)=>{
                if(gen!==this._gen||e)return;
                this._phone=p;let connected=p.Connected===true,activity='';
                const update=()=>{
                    const next=!!p.g_name_owner&&p.Connected===true;
                    this._phoneReading(p,next,next!==connected);
                    if(next!==connected){
                        connected=next;
                        this._later('phone',380,()=>{
                            if(connected!==next)return;
                            const valid=next&&Number.isInteger(p.Battery)&&p.Battery>=0&&p.Battery<=100;
                            const low=valid&&!p.Charging&&p.Battery<=20&&this._settings.get_boolean('phone-low');
                            this._event(low?'phone-low':'synapse','phone-symbolic',next?(low?'Phone battery low':p.Charging?'Phone charging':'Phone connected'):'Phone disconnected',low?'#ffd483':next?'#7ce5b5':'#c0cbe2',valid?p.Battery:null);
                        });
                    }
                    const text=next?p.Activity??'':'';
                    if(text!==activity){
                        activity=text;
                        const m=/^(Sending|Receiving) (\d{1,3})%$/.exec(text);
                        this._progress(m);
                        if(m)this._event('transfers',m[1]==='Sending'?'go-up-symbolic':'go-down-symbolic',m[1],'#89e4cc',Math.min(100,Number(m[2])),4200);
                        else if(this._resume?.[4]!==100){this._stop('resume');this._resume=null;}
                    }
                };
                this._hook(p,'notify::g-name-owner',update);
                this._hook(p,'g-properties-changed',update);
                update();
            },null,Gio.DBusProxyFlags.DO_NOT_AUTO_START);
        });
        this._try('bluetooth',()=>{
            const bus=Gio.DBus.system,props='org.freedesktop.DBus.Properties',device='org.bluez.Device1';
            const get=(path,iface,fn)=>bus.call('org.bluez',path,props,'GetAll',new GLib.Variant('(s)',[iface]),
                null,Gio.DBusCallFlags.NO_AUTO_START,1600,null,(b,res)=>{
                    let data={};
                    try{data=b.call_finish(res).deepUnpack()[0];}catch(_){}
                    if(gen===this._gen)fn(data);
                });
            const seen=new Map();
            const show=(path,on)=>{
                if(!this._enabled('bluetooth'))return;
                const ticket={};seen.set(path,ticket);
                this._later('blue'+path,on?650:160,()=>{
                    get(path,device,info=>{
                        if(seen.get(path)!==ticket)return;
                        const title=String(info.Alias?.deepUnpack()??info.Name?.deepUnpack()??'Bluetooth device')
                            .replace(/[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/g,'').trim();
                        const name=Array.from(title).slice(0,26).join('')||'Bluetooth';
                        const send=percent=>{
                            if(seen.get(path)!==ticket)return;
                            seen.delete(path);
                            const tail=on?'Connected':'Disconnected';
                            const pct=Number.isFinite(percent)&&percent>=0&&percent<=100?' · '+percent+'%':'';
                            this._event('bluetooth','bluetooth-active-symbolic',name+' · '+tail+pct,'#91c7ff',null,2400);
                        };
                        if(on)get(path,'org.bluez.Battery1',d=>send(d.Percentage?.deepUnpack()));else send();
                    });
                });
            };
            const id=bus.signal_subscribe('org.bluez',props,'PropertiesChanged',null,device,Gio.DBusSignalFlags.NONE,
                (_b,_s,path,_i,_n,parameters)=>{
                    const v=parameters.deepUnpack()[1].Connected?.deepUnpack();
                    if(typeof v==='boolean')show(path,v);
                });
            this._subscriptions.push([bus,id]);
        });
    }
    _duplicate(n){
        if(!n||n.urgency>=2||!this._settings.get_boolean('filter')||this._blocked())return false;
        const title=clean(n.title),src=clean(n.source?.title);
        if(/critical|error|fail|blocked|request|warning|low battery|pairing|denied|cancel/.test(clean(n.body)))return false;
        if(src.includes('synapse') && /^quickdrop • file (sent|received)$/.test(title)){
            this._progress(null);if(this._enabled('transfers'))this._tone('ping');
            return this._event('transfers','emblem-ok-symbolic',title.endsWith('sent')?'File sent':'File received','#7ce5b5',100,1900);
        }
        if(this._kind && this._wrap.visible && this._enabled(this._kind)){
            if(this._kind==='synapse'&&src.includes('synapse')&&/^phone (dis)?connected$/.test(title))return true;
            if(this._kind==='caps'&&/^caps lock (on|off)$/.test(title))return true;
            if(this._kind==='bluetooth'&&src.includes('bluetooth')&&/^(device |bluetooth )?(dis)?connected$/.test(title))return true;
            if(this._kind==='study'&&src.includes('study shield')&&/^(study shield )?(active|off|activated|deactivated)$/.test(title))return true;
        }
        return false;
    }
    _filters(){
        const owner=this;
        function suppress(n){
            if(!owner._allowed() || !owner._settings.get_boolean('filter') || !owner._battery?.IsPresent)return false;
            if(!n || n.urgency>=2 || n.isCritical)return false;
            const src=clean(n.source?.title);
            const recent=GLib.get_monotonic_time()-owner._last<3500000;
            if(!recent && !/^(?:power|power manager|battery|power settings|gnome settings daemon|power management)$/.test(src))return false;
            if(!routine(n.title,n.body,false))return false;
            if(!recent){
                const text=clean(n.title+' '+(n.body??''));
                const unplug=/unplugged|disconnected|on battery/.test(text);
                if(owner._power?.OnBattery===unplug)return false;
            }
            return true;
        }
        const proto=MessageTray.Source?.prototype;
        for (const key of ['addNotification','showNotification']) {
            if(typeof proto?.[key]!=='function')continue;
            this._inject.overrideMethod(proto,key,original=>function(n,...args){
                try { if(owner._duplicate(n)||suppress(n))return; } catch(_) {}
                return original.call(this,n,...args);
            });
        }
        if(typeof Main.osdWindowManager?.show==='function')
            this._inject.overrideMethod(Main.osdWindowManager,'show',original=>function(m,icon,label,...args){
                try{
                    if(owner._osd(icon,args[0],args[1]))return;
                    if(owner._allowed() && owner._settings.get_boolean('filter') &&
                       GLib.get_monotonic_time()-owner._last<3500000 &&
                       /battery|charger|ac-adapter/.test(icon?.to_string?.()??'') &&
                       routine(label,'',false))return;
                }catch(_){}
                return original.call(this,m,icon,label,...args);
            });
    }
    _place(){
        const m=Main.layoutManager.primaryMonitor,w=this._wrap;
        if(!m||!w?.visible)return;
        const bottom=this._desk?.visible?(this._desk.height||250):this._player?.mode?this._player.root.height:0;
        w.set_position(Math.round(m.x+(m.width-w.width)/2),m.y+(bottom?bottom+18:14));
    }
    _deskClose(){
        this._stop('deskClock');
        this._desk?.hide();
        this._place();
    }
    _dashboard(){
        if(this._blocked()||!this._settings.get_boolean('dashboard'))return;
        if(this._desk?.visible){this._deskClose();return;}
        this._player?.hide(true);
        const m=Main.layoutManager.primaryMonitor;
        if(!this._desk){
            const box=(vertical,style_class)=>new St.BoxLayout({vertical,style_class});
            const row=(parent,style='hx4-row')=>{
                const r=box(false,style);parent.add_child(r);return r;
            };
            const label=(p,s,style='hx4-text',fill=false)=>{
                const a=new St.Label({text:s,style_class:style,x_expand:fill,y_align:Clutter.ActorAlign.CENTER});
                p.add_child(a);return a;
            };
            const button=(p,s,f)=>{
                const b=new St.Button({label:s,style_class:'hx4-button',accessible_name:s,can_focus:true,y_align:Clutter.ActorAlign.CENTER});
                b.connect('clicked',()=>{if(!this._blocked())f();});p.add_child(b);return b;
            };
            const d=this._desk=box(true,'hx4-desk');
            d.reactive=true;d.hide();
            const top=row(d);
            label(top,'ORBIT    /    04','hx4-head',true);
            button(top,'Media',()=>{if(this._player&&!this._player.blocked()){this._deskClose();this._player.expand();}});
            button(top,'Close',()=>this._deskClose());
            const data=row(d,'hx4-stats');
            const stat=title=>{
                const v=box(true,'hx4-stat');v.x_expand=true;data.add_child(v);
                label(v,title,'hx4-micro');return label(v,'—','hx4-val');
            };
            this._pc=stat('LAPTOP');this._cell=stat('SYNAPSE');
            this._status=label(d,'','hx4-text');
            const clockrow=row(d);
            this._timeText=label(clockrow,'Timer','hx4-time',true);
            this._pause=button(clockrow,'Pause',()=>this._pauseTimer());
            this._cancelTimer=button(clockrow,'Cancel',()=>this._resetTimer());
            this._meter=new St.Widget({layout_manager:new Clutter.BinLayout(),height:5,style_class:'hx3-track',x_expand:true});
            this._bar=new St.Widget({style_class:'hx4-fill',x_expand:true,y_expand:true});
            this._bar.set_pivot_point(0,.5);this._meter.add_child(this._bar);d.add_child(this._meter);
            this._presets=row(d);
            for(const n of [5,15,25,50])button(this._presets,n+' min',()=>this._begin(n*60));
            Main.layoutManager.addTopChrome(d,{affectsInputRegion:true,affectsStruts:false,trackFullscreen:false});
        }
        const d=this._desk;
        d.width=Math.min(394,m.width-20);d.set_position(Math.round(m.x+(m.width-d.width)/2),m.y+10);
        d.remove_all_transitions();d.show();this._deskUpdate();this._place();
        d.opacity=255;d.translation_y=0;
        if(this._prefs.get_boolean('enable-animations')){
            d.opacity=0;d.translation_y=-22;
            d.ease({opacity:255,translation_y:0,duration:220,mode:Clutter.AnimationMode.EASE_OUT_CUBIC});
        }
    }
    _deskUpdate(){
        if(!this._desk?.visible)return;
        const b=this._battery,p=this._phone;
        this._pc.text=b?.IsPresent&&Number.isFinite(b.Percentage)?Math.round(b.Percentage)+'%'+(this._power?.OnBattery===false?'  ·  AC':''):'—';
        this._cell.text=!this._settings.get_boolean('synapse')?'Off':!p?.Connected||!p.g_name_owner?'Offline':
            p.Battery>=0&&p.Battery<=100?p.Battery+'%'+(p.Charging?'  ·  AC':''):'Connected';
        const t=this._transfer;
        this._status.text=t&&this._settings.get_boolean('transfers')?t[0]+'   ·   '+t[1]+'%':
            this._tile?._snapshot?.active?'Study Shield active':this._estimate()||'No active transfer';
        const run=this._deadline>0,active=run||this._remaining>0;
        this._pause.visible=this._cancelTimer.visible=active;
        this._presets.visible=!active;
        this._pause.label=run?'Pause':'Resume';
        const secs=run?Math.max(0,Math.ceil((this._deadline-GLib.get_monotonic_time())/1e6)):this._remaining;
        this._timeText.text=active?clock(Math.ceil(secs)*1e6):'Timer';
        this._meter.visible=active;
        if(active)this._bar.scale_x=Math.min(1,Math.max(.001,secs/this._totalSecs));
        this._place();
        this._later('deskClock',run?1000:2000,()=>this._deskUpdate());
    }
    _estimate(){
        const b=this._battery;
        if(!b?.IsPresent)return '';
        const charging=b.State===1;
        const sec=charging?b.TimeToFull:b.State===2?b.TimeToEmpty:0;
        if(!Number.isFinite(sec)||sec<=0||sec>360000)return '';
        const n=Math.ceil(sec/60);
        const duration=((n>=60?Math.floor(n/60)+'h ':'')+(n%60?n%60+'m':'')).trim();
        return '≈ '+duration+(charging?' to full':' left');
    }
    _begin(s){
        if(!Number.isFinite(s)||s<=0||s>3000)return;
        if(!this._remaining)this._totalSecs=s;
        this._remaining=0;this._deadline=GLib.get_monotonic_time()+s*1e6;
        this._later('countdown',Math.ceil(s*1000),()=>{
            this._resetTimer();
            if(this._blocked())this._due=true;
            else this._event('dashboard','alarm-symbolic','Timer finished','#c5f4d9',null,5100);
        });
        this._deskUpdate();
    }
    _pauseTimer(){
        if(this._deadline){
            this._remaining=Math.max(.01,(this._deadline-GLib.get_monotonic_time())/1e6);
            this._stop('countdown');this._deadline=0;this._deskUpdate();
        }else this._begin(this._remaining);
    }
    _resetTimer(){
        this._stop('countdown');this._remaining=this._deadline=0;this._due=false;this._deskUpdate();
    }
    _setup4(){
        this._remaining=this._deadline=0;this._due=false;this._desk=null;this._phone=null;
        const close=()=>this._deskClose();
        for(const [o,k] of [[Main.overview,'showing'],[Main.layoutManager,'monitors-changed'],[Main.sessionMode,'updated'],[global.display,'in-fullscreen-changed']])
            this._hook(o,k,close);
        for(const [o,k] of [[Main.overview,'hidden'],[Main.sessionMode,'updated']])
            this._hook(o,k,()=>this._later('due',600,()=>{
                if(this._due&&!this._blocked()){this._due=false;this._event('dashboard','alarm-symbolic','Timer finished','#c5f4d9',null,5100);}
            }));
        this._hook(this._settings,'changed::dashboard',()=>{
            if(!this._settings.get_boolean('dashboard')){close();this._resetTimer();}
        });
        this._hook(global.stage,'captured-event',(_s,e)=>{
            if(!this._desk?.visible)return Clutter.EVENT_PROPAGATE;
            if(e.type()===Clutter.EventType.KEY_PRESS&&e.get_key_symbol()===Clutter.KEY_Escape){
                close();return Clutter.EVENT_STOP;
            }
            if(e.type()===Clutter.EventType.BUTTON_PRESS||e.type()===Clutter.EventType.TOUCH_BEGIN){
                const a=global.stage.get_event_actor(e);
                if(!a||!this._desk.contains(a))close();
            }
            return Clutter.EVENT_PROPAGATE;
        });
        this._try('dashboard shortcut',()=>{
            const bind=()=>{
                if(!this._settings.get_boolean('dashboard')){
                    if(this._shortcut)global.display.ungrab_accelerator(this._shortcut);
                    this._shortcut=0;return;
                }
                if(this._shortcut)return;
                this._shortcut=global.display.grab_accelerator('<Super><Shift>o',Meta.KeyBindingFlags.NONE);
            if(!this._shortcut)return;
            Main.wm.allowKeybinding(Meta.external_binding_name_for_action(this._shortcut),Shell.ActionMode.NORMAL);
            };
            bind();this._hook(this._settings,'changed::dashboard',bind);
            this._hook(global.display,'accelerator-activated',(_d,id)=>{if(this._shortcut&&id===this._shortcut)this._dashboard();});
        });
    }
    _create(){
        const mid=Clutter.ActorAlign.CENTER;
        const wrap=this._wrap=new St.Widget({layout_manager:new Clutter.BinLayout(),reactive:false,visible:false,can_focus:false,height:52});
        this._back=new St.Widget({style_class:'hx-orbit-back',x_expand:true,y_expand:true,reactive:false});
        this._back.set_pivot_point(.5,.5);wrap.add_child(this._back);
        const row=this._row=new St.BoxLayout({style_class:'hx-orbit-content',reactive:false,y_align:mid,x_align:mid});
        this._icon=new St.Icon({icon_size:21,y_align:mid});
        this._pct=new St.Label({style_class:'hx-orbit-charge',y_align:mid});
        this._desc=new St.Label({style_class:'hx-orbit-state',y_align:mid});
        const gauge=this._gauge=new St.Widget({layout_manager:new Clutter.FixedLayout(),width:38,height:16,y_align:mid});
        this._outline=new St.Widget({width:35,height:16});
        this._tip=new St.Widget({width:2,height:6,x:36,y:5});
        this._fill=new St.Widget({height:10,x:3,y:3});
        for(const a of [this._outline,this._tip,this._fill])gauge.add_child(a);
        for(const a of [this._icon,this._pct,this._desc,gauge])row.add_child(a);
        this._track=new St.Widget({layout_manager:new Clutter.FixedLayout(),width:104,height:6,y_align:mid,visible:false});
        this._track.set_style('background-color: #343741;border-radius: 3px;');
        this._line=new St.Widget({width:104,height:6});
        this._line.set_pivot_point(0,.5);
        this._track.add_child(this._line);row.add_child(this._track);
        wrap.add_child(row);
        wrap.reactive=true;
        wrap.connect('button-press-event',(_w,e)=>{
            if(e.get_button()===3&&this._settings.get_boolean('dashboard')){
                this._hide();this._dashboard();return Clutter.EVENT_STOP;
            }
            if(e.get_button()!==1)return Clutter.EVENT_PROPAGATE;
            if(this._kind==='dashboard'){this._hide();if(!this._desk?.visible)this._dashboard();return Clutter.EVENT_STOP;}
            if(!this._player?.active||this._player.blocked()){
                if(!this._settings.get_boolean('dashboard'))return Clutter.EVENT_PROPAGATE;
                this._hide();this._dashboard();return Clutter.EVENT_STOP;
            }
            this._player.expand();return Clutter.EVENT_STOP;
        });
        Main.layoutManager.addTopChrome(wrap,{affectsInputRegion:true,affectsStruts:false,trackFullscreen:false});
    }
    _update(plug,value,state,animate){
        const level=Math.max(0,Math.min(100,Math.round(value)));
        const eta=this._settings.get_boolean('eta')&&this._battery?.State===state&&Math.round(this._battery.Percentage)===level?this._estimate():'';
        const status=description(plug,level,state)+(eta?'  ·  '+eta:'');
        const key=String(plug)+level+status;
        if (!animate && key===this._key)return;
        this._key=key;
        if (this._plug!==plug) {
            this._plug=plug;
            const color=plug?'#66eda0':'#c9daff';
            this._icon.icon_name=plug?'battery-good-charging-symbolic':'battery-good-symbolic';
            this._icon.set_style('color: '+color+';');
            this._outline.set_style('border: 1px solid '+color+'; border-radius: 4px;');
            this._tip.set_style('background-color: '+color+';border-radius: 1px;');
            this._fill.set_style('background-color: '+color+';border-radius: 2px;');
        }
        if(this._pct.text!==level+'%')this._pct.text=level+'%';
        if(this._desc.text!==status)this._desc.text=status;
        const width=Math.max(1,Math.round(29*level/100));
        if(this._fill.width!==width)this._fill.width=width;
    }
    _paint(spec,motion,changed){
        const {icon,color,title,level,ratio}=spec;
        this._key=null;this._plug=null;
        this._gauge.hide();
        if(this._icon.icon_name!==icon)this._icon.icon_name=icon;
        if(this._tint!==color){
            this._tint=color;
            this._icon.set_style('color: '+color+';');
            this._line.set_style('background-color: '+color+';border-radius: 3px;');
        }
        if(this._desc.text!==title)this._desc.text=title;
        if(level===null){this._pct.hide();this._track.hide();return;}
        this._pct.show();this._track.show();
        this._pct.text=level+'%';
        const target=Math.max(0,Math.min(1,ratio??level/100));
        if(changed)this._line.scale_x=.01;
        if(motion)this._line.ease({scale_x:target,duration:changed?240:100,mode:Clutter.AnimationMode.EASE_OUT_QUAD});
        else this._line.scale_x=target;
    }
    _show(plug,value,state,spec=null){
        if(this._player?.mode!==2&&!this._player?.pinned)this._player?.hide(true);
        for(const k of ['dismiss','finish','telemetry'])this._stop(k);
        const w=this._wrap, enter=!w.visible, kind=spec?.kind??'active';
        const motion=this._prefs.get_boolean('enable-animations');
        const mode=Clutter.AnimationMode.EASE_IN_OUT_SINE;
        const m=Main.layoutManager.primaryMonitor;
        if(!m)return;
        const changed=!spec||enter||kind!==this._kind||this._leaving||this._title!==spec?.title;
        this._title=spec?.title;
        this._kind=kind;this._leaving=false;
        if(changed)for(const a of [w,this._row,this._back,this._fill,this._line])a.remove_all_transitions();
        if(spec)this._paint(spec,motion,changed);
        else{
            this._tint=null;
            this._gauge.show();this._pct.show();this._track.hide();
            this._update(plug,value,state,true);
            this._lastEvent=GLib.get_monotonic_time();
        }
        if(changed){
            w.opacity=255;const oldWidth=w.width*this._back.scale_x;
            if(enter){
                w.translation_y=motion?-70:0;
                this._fill.scale_x=motion ? .06:1;
                w.show();
            }
            const min=spec?(spec.level===null?194:312):268;
            const width=Math.min(m.width-20,Math.max(min,Math.ceil(this._row.get_preferred_width(-1)[1])+12));
            w.width=width;
            this._place();
            if(enter&&(this._player?.mode||this._desk?.visible))w.translation_y=motion?-7:0;
            if(motion){
                this._back.scale_x=enter ? .74:Math.max(.35,Math.min(2.5,oldWidth/width));
                this._row.opacity=enter?0:72;
                const delay=enter?48:0, duration=enter?360:190;
                w.ease({translation_y:0,delay,duration,mode});
                this._back.ease({scale_x:1,delay,duration,mode});
                this._row.ease({opacity:255,delay:enter?155:0,duration:enter?208:130,mode});
                if(!spec)this._fill.ease({scale_x:1,delay:enter?255:0,duration:enter?380:135,mode});
            }else{
                w.translation_y=0;this._row.opacity=255;
                this._back.scale_x=this._fill.scale_x=1;
            }
        }
        this._later('dismiss',(spec?.ms??2500)+(motion&&changed?(enter?408:190):0),()=>{
            if(!motion){this._hide();return;}
            this._leaving=true;
            this._row.ease({opacity:0,duration:175,mode});
            this._back.ease({scale_x:.74,duration:300,mode});
            w.ease({translation_y:this._player?.mode||this._desk?.visible?-8:-70,opacity:0,duration:300,mode});
            this._later('finish',340,()=>this._hide());
        });
    }
    _hide(){
        for(const k of ['dismiss','finish','telemetry'])this._stop(k);
        this._wrap.remove_all_transitions();this._wrap.hide();this._shown=null;this._kind=null;this._leaving=false;this._stop('resume');this._resume=null;
    }
    disable(){
        this._try('media cleanup',()=>this._player?.destroy());this._player=null;
        this._gen=null;
        if(this._shortcut){global.display.ungrab_accelerator(this._shortcut);this._shortcut=0;}
        if(this._desk){Main.layoutManager.removeChrome(this._desk);this._desk.destroy();}
        this._meter=this._bar=this._desk=this._pc=this._cell=this._timeText=this._pause=this._cancelTimer=this._status=this._presets=this._phone=null;
        this._clearFrost?.();this._clearFrost=null;
        this._veil?.destroy();this._veil=null;this._listening=null;this._transfer=null;
        for(const k of [...this._jobs.keys()])this._stop(k);
        this._inject.clear();
        this._sinkOff?.();this._sinkOff=null;this._micOff?.();this._tileOff?.();this._tile=this._tileOff=this._micOff=this._keys=null;
        for(const [bus,id] of this._subscriptions)bus.signal_unsubscribe(id);
        this._subscriptions=[];this._track=this._line=this._gauge=null;
        for(const [o,id] of this._signals)o.disconnect(id);
        this._signals=[];
        Main.layoutManager.removeChrome(this._wrap);
        this._wrap.destroy();
        this._power=this._battery=this._wrap=this._settings=this._prefs=this._row=this._back=this._icon=this._pct=this._desc=this._tip=this._fill=this._outline=null;
    }
}
