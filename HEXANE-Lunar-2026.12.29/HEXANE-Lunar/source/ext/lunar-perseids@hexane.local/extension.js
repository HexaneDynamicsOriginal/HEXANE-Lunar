import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class Perseids extends Extension {
    enable(){
        this.timer=0;this.star=null;this.first=true;this.links=[];
        const cancel=this.cancel=new Gio.Cancellable();
        const watch=(obj,name)=>this.links.push([obj,obj.connect(name,()=>this.sync())]);
        watch(Main.overview,'showing');watch(Main.overview,'hidden');
        watch(Main.layoutManager,'monitors-changed');
        watch(global.display,'notify::focus-window');
        watch(global.workspace_manager,'active-workspace-changed');
        watch(global.window_manager,'map');watch(global.window_manager,'unminimize');
        watch(global.window_manager,'minimize');watch(global.window_manager,'destroy');
        watch(St.Settings.get(),'notify::enable-animations');
        Gio.DBusProxy.new_for_bus(Gio.BusType.SYSTEM,Gio.DBusProxyFlags.NONE,null,
            'org.freedesktop.UPower','/org/freedesktop/UPower','org.freedesktop.UPower',
            cancel,(_s,result)=>{
                try{
                    const power=Gio.DBusProxy.new_for_bus_finish(result);
                    if(cancel.is_cancelled())return;
                    this.power=power;watch(power,'g-properties-changed');this.sync();
                }catch(e){if(!cancel.is_cancelled())console.warn('Perseids: '+e);}
            });
    }
    reschedule(){if(this.cancel?.is_cancelled()===false){this.stop();this.sync();}}
    session(){return Main.extensionManager.lookup('lunar@hexane.local')?.stateObj?._session;}
    ready(){
        const m=Main.layoutManager.primaryMonitor;
        if(!m||m.inFullscreen||Main.overview.visible||Main.sessionMode.isLocked||
            !St.Settings.get().enable_animations||this.power?.get_cached_property('OnBattery')?.unpack()!==false)return false;
        if(this.session()?.focus||this.session()?.options?.showStars===false)return false;
        return !global.display.get_tab_list(Meta.TabList.NORMAL,global.workspace_manager.get_active_workspace())
            .some(w=>!w.minimized&&!w.skip_taskbar&&w.get_monitor()===m.index&&w.showing_on_its_workspace());
    }
    sync(){
        if(!this.ready()){
            this.stop();
            if(this.session()?.focus&&this.power?.get_cached_property('OnBattery')?.unpack()===false)
                this.timer=GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT,60,()=>{this.timer=0;this.sync();return GLib.SOURCE_REMOVE;});
            return;
        }
        if(this.timer||this.star)return;
        this.timer=GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT,this.first?4:Math.round((this.session()?.options?.starTime??60)*(.60+.8*Math.random())),()=>{
            this.timer=0;
            if(this.ready())this.shoot();
            else if(this.power?.get_cached_property('OnBattery')?.unpack()===false){
                // Study mode may end with no window event.
                this.timer=GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT,60,()=>{this.timer=0;this.sync();return GLib.SOURCE_REMOVE;});
            }
            return GLib.SOURCE_REMOVE;
        });
    }
    shoot(){
        const m=Main.layoutManager.primaryMonitor;
        const layer=Main.layoutManager._backgroundGroup;
        if(!layer?.get_parent())return;
        const left=Math.random()<.52;
        const travel=Math.min(250,m.width*.145);
        const len=Math.round(travel*.43);
        const trail=this.star=new St.Widget({reactive:false,width:len,height:2,opacity:0,
            style:'background-gradient-direction: horizontal; background-gradient-start: rgba(210,230,255,0); background-gradient-end: rgba(219,237,255,.91); border-radius: 1px;'});
        const head=new St.Widget({width:4,height:4,reactive:false,style:'background-color: #f6faff; border-radius: 2px; box-shadow: 0 0 7px 2px rgba(172,212,255,.78);'});
        trail.add_child(head);head.set_position(len-2,-1);
        const angle=(left?1:-1)*(.44+.3*Math.random());
        const x=left ? 0.035 : 0.966;
        trail.set_position(Math.round(m.x+m.width*x),Math.round(m.y+m.height*(.13+.46*Math.random())));
        trail.rotation_angle_z=(left?0:180)+angle*180/Math.PI;
        layer.get_parent().insert_child_above(trail,layer);
        this.first=false;
        const linear=Clutter.AnimationMode.LINEAR;
        trail.ease({translation_x:(left?1:-1)*travel*Math.cos(angle),translation_y:travel*Math.abs(Math.sin(angle)),duration:860,mode:linear,
            onComplete:()=>{if(this.star===trail){this.star=null;trail.destroy();this.sync();}}});
        trail.ease({opacity:227,duration:145,mode:linear,onComplete:()=>{
            if(this.star===trail)trail.ease({opacity:0,delay:220,duration:475,mode:linear});
        }});
    }
    stop(){
        if(this.timer)GLib.Source.remove(this.timer);
        this.timer=0;
        const old=this.star;this.star=null;old?.destroy();
    }
    disable(){
        this.cancel.cancel();
        for(const [obj,id] of this.links)obj.disconnect(id);
        this.links=[];this.stop();this.power=null;
    }
}
