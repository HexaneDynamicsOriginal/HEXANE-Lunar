import * as QS from 'resource:///org/gnome/shell/ui/quickSettings.js';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import {Panel,Glass} from './glass.js';
import * as DND from 'resource:///org/gnome/shell/ui/dnd.js';
import {Desk} from './desk.js';

const HX_PALETTE=[[255, 186, 186], [255, 212, 186], [255, 238, 186], [246, 255, 186], [221, 255, 186], [195, 255, 186], [186, 255, 203], [186, 255, 229], [186, 255, 255], [186, 229, 255], [186, 203, 255], [195, 186, 255], [221, 186, 255], [246, 186, 255], [255, 186, 238], [255, 186, 212]];
function lunarPulse(h) {
    const quick=Main.panel.statusArea.quickSettings;
    const menu=quick.menu;
    const indicator=new QS.SystemIndicator();
    const strip=new St.BoxLayout({style_class:'hx-pulse-inner',x_expand:true});
    const item=new St.Button({style_class:'hx-pulse',child:strip,x_expand:true,can_focus:true,
        accessible_name:'PULSE • Open hardware statistics'});
    const id=new St.BoxLayout({style_class:'hx-brand',y_align:Clutter.ActorAlign.CENTER});
    id.add_child(new St.Icon({icon_name:'utilities-system-monitor-symbolic',icon_size:17,y_align:Clutter.ActorAlign.CENTER}));
    id.add_child(new St.Label({text:'PULSE',y_align:Clutter.ActorAlign.CENTER}));
    strip.add_child(id);
    const labels=[],bars=[];
    for(const name of ['CPU','RAM','TEMP']){
        const col=new St.BoxLayout({vertical:true,style_class:'hx-metric',x_expand:true,y_align:Clutter.ActorAlign.CENTER});
        const line=new St.BoxLayout({style_class:'hx-reading'});
        line.add_child(new St.Label({text:name,style_class:'hx-unit',x_expand:true,y_align:Clutter.ActorAlign.CENTER}));
        const value=new St.Label({text:'—',style_class:'hx-number'});labels.push(value);
        line.add_child(value);col.add_child(line);
        const track=new St.Widget({style_class:'hx-track-meter',height:4,x_expand:true,layout_manager:new Clutter.BinLayout()});
        const fill=new St.Widget({style_class:'hx-track-fill',x_expand:true,y_expand:true});
        fill.set_pivot_point(0,.5);fill.scale_x=0;
        bars.push(fill);track.add_child(fill);col.add_child(track);strip.add_child(col);
    }
    indicator.quickSettingsItems.push(item);
    let proc=null;
    function stop(){
        const p=proc;proc=null;
        if(p){try{p.force_exit();}catch(_){}}
    }
    h.clean(()=>{stop();item.destroy();indicator.destroy();});
    quick.addExternalIndicator(indicator,2);
    h.hook(item,'clicked',()=>{
        menu.close();
        Gio.Subprocess.new(['/usr/bin/python3','-I',GLib.get_user_data_dir()+'/hexane-settings/settings.py','--pulse'],Gio.SubprocessFlags.NONE);
    });
    h.tint=rgb=>{
        id.set_style('color: rgb('+rgb.join(',')+');');
        for(const bar of bars)bar.set_style('background-color: rgb('+rgb.join(',')+');');
    };
    function start(){
        if(proc||!menu.isOpen||Main.sessionMode.isLocked)return;
        for(const v of labels)v.text='—';
        for(const b of bars)b.scale_x=0;
        const p=proc=Gio.Subprocess.new(['/usr/bin/python3','-I','-B',h.path+'/studio.py','pulse'],
            Gio.SubprocessFlags.STDOUT_PIPE|Gio.SubprocessFlags.STDERR_SILENCE);
        const stream=new Gio.DataInputStream({base_stream:p.get_stdout_pipe()});
        const read=()=>stream.read_line_async(GLib.PRIORITY_DEFAULT,h.cancel,(_s,result)=>{
            if(proc!==p||h.cancel.is_cancelled())return;
            try{
                const data=JSON.parse(stream.read_line_finish_utf8(result)[0]);
                if(!Array.isArray(data)||data.length!==3)return stop();
                data.forEach((v,i)=>{
                    const valid=Number.isFinite(v);
                    const text=valid?v+(i===2?'°C':'%'):'—';
                    if(labels[i].text!==text)labels[i].text=text;
                    bars[i].ease({scale_x:valid?Math.max(0,Math.min(1,v/100)):0,duration:300,mode:Clutter.AnimationMode.EASE_OUT_QUAD});
                });
                read();
            }catch(_){stop();}
        });
        read();
    }
    h.hook(menu,'open-state-changed',(_menu,open)=>open?start():stop());
    h.hook(Main.sessionMode,'updated',()=>{if(Main.sessionMode.isLocked)stop();});
    if(menu.isOpen)start();
}
function lunarAppearance(h){
    const quick=Main.panel.statusArea.quickSettings.menu.actor;
    const banners=Main.messageTray?._bannerBin;
    let pending=null,theme=null;
    const targets=[quick,banners].filter(a=>a?.add_style_class_name);
    const clear=()=>{if(theme)for(const o of targets)o.remove_style_class_name(theme);theme=null;};
    h.clean(clear);
    const refresh=()=>{
        if(pending)h.forget(pending);
        pending=h.later(320,()=>{
            pending=null;
            h.python('studio.py',['appearance'],out=>{
                if(!out)return;
                const rgb=JSON.parse(out);
                if(!Array.isArray(rgb)||rgb.length!==3||!rgb.every(v=>Number.isInteger(v)&&v>=0&&v<=255))return;
                clear();
                if(h.options.accent!==false){
                    h.tint?.(rgb);
                    const palette=HX_PALETTE;
                    const d=c=>c.reduce((a,v,i)=>a+(v-rgb[i])**2,0);
                    theme='hx-tone-'+palette.map(d).indexOf(Math.min(...palette.map(d)));
                    for(const o of targets)o.add_style_class_name(theme);
                }
            });
        });
    };
    const bg=new Gio.Settings({schema_id:'org.gnome.desktop.background'});
    for(const k of ['picture-uri','picture-uri-dark'])h.hook(bg,'changed::'+k,refresh);
    const ui=new Gio.Settings({schema_id:'org.gnome.desktop.interface'});
    h.hook(ui,'changed::color-scheme',refresh);
    if(h.options.moon)h.every(3600000,refresh);
    refresh();
}
function lunarMotion(h){
    const wm=global.window_manager;
    if(!wm?.connect_after)return;
    for(const [signal,mode] of [['map',Clutter.AnimationMode.EASE_OUT_BACK],['destroy',Clutter.AnimationMode.EASE_IN_BACK]]){
        const key=wm.connect_after(signal,(_wm,a)=>h.part('window easing',()=>{
            if(!a?.meta_window||a.meta_window.get_window_type()!==Meta.WindowType.NORMAL||Main.sessionMode.isLocked)return;
            for(const k of ['scale-x','scale-y']){
                const t=a.get_transition(k);
                if(t && t.get_duration()>0 && t.get_duration()<650)t.set_progress_mode(mode);
            }
        }));
        h.clean(()=>wm.disconnect(key));
    }
}

class Session {
    constructor(extension) {
        this.path=extension.path;
        this.settings=extension.getSettings();
        this.options={"pulse": true, "accent": true, "moon": false, "lockMatch": true, "unify": false, "artTint": true, "liveBars": true, "studyFocus": true, "fade": true, "highlights": true, "spring": true, "targets": true};
        this.prefPath=GLib.get_user_config_dir?.()+'/hexane-settings/lunar.json';
        try {
            const data=JSON.parse(new TextDecoder().decode(GLib.file_get_contents(this.prefPath)[1]));
            for (const [key,min,max] of [['flowTime',180,480],['starTime',20,180],['size',60,116],["top",4,36],['opacity',40,100],['joined',40,100],['speed',120,600],['height',46,54]]) {
                const v=data[key];
                if (Number.isInteger(v)&&v>=min&&v<=max) this.options[key]=v;
            }
            for(const k of ["flowQuick","flowDate","showStars","ecoMode","pulse", "accent", "moon", "lockMatch", "unify", "artTint", "liveBars", "studyFocus", "fade", "highlights", "spring", "targets"])if(typeof data[k]==='boolean')this.options[k]=data[k];
            this.options.twelve=data.twelve===true;
            this.options.token=typeof data.token==='string'?data.token.slice(0,40):'';
        } catch (_) {}
        this.cancel=new Gio.Cancellable();
        this.sources=new Set();
        this.children=new Set();
        this.end=[];
        this.reported=new Set();
    }
    part(name,fn) {
        try {return fn();}
        catch(e) {
            if(!this.reported.has(name)) {
                console.warn('Hexane Lunar / '+name+': '+e.message);
                this.reported.add(name);
            }
        }
        return undefined;
    }
    clean(fn) {this.end.push(fn);}
    hook(o,name,fn) {
        if (!o) return;
        this.part(name,()=>{
            const id=o.connect(name,(...args)=>this.cancel.is_cancelled()?false:this.part(name,()=>fn(...args)));
            this.clean(()=>{if (o) o.disconnect(id);});
        });
    }
    timer(ms,fn,again) {
        const id=GLib.timeout_add(GLib.PRIORITY_DEFAULT,Math.max(1,Math.round(ms)),()=>{
            if (!again) this.sources.delete(id);
            if (this.cancel.is_cancelled()) return GLib.SOURCE_REMOVE;
            this.part('timer '+ms,fn);
            return again?GLib.SOURCE_CONTINUE:GLib.SOURCE_REMOVE;
        });
        this.sources.add(id);
        return id;
    }
    every(ms,fn){this.timer(ms,fn,true);}
    later(ms,fn){return this.timer(ms,fn,false);}
    forget(id) {
        if (this.sources.delete(id)) GLib.Source.remove(id);
    }
    python(script,args,cb) {
        const p=Gio.Subprocess.new(['/usr/bin/python3','-I','-B',this.path+'/'+script,...args],
            Gio.SubprocessFlags.STDOUT_PIPE|Gio.SubprocessFlags.STDERR_SILENCE);
        this.children.add(p);
        p.communicate_utf8_async(null,this.cancel,(_p,res)=>{
            let data='';
            try {
                const results=p.communicate_utf8_finish(res);
                const stdout=typeof results[0]==='boolean'?results[1]:results[0];
                data=stdout?.trim()??'';
            } catch (_) {}
            if (this.cancel.is_cancelled()) return;
            this.children.delete(p);
            this.part(script,()=>cb(data));
        });
        return p;
    }
    bind(name,fn) {
        this.part(name,()=>{
            const action=Main.wm.addKeybinding(name,this.settings,Meta.KeyBindingFlags.NONE,
                Shell.ActionMode.NORMAL,()=>this.part(name,fn));
            if (action!==Meta.KeyBindingAction.NONE)
                this.clean(()=>Main.wm.removeKeybinding(name));
        });
    }
    close() {
        this.cancel.cancel();
        for (const p of this.children) this.part('helper',()=>p.force_exit());
        this.children.clear();
        for(const id of this.sources) GLib.Source.remove(id);
        this.sources.clear();
        for(const fn of this.end.reverse()) this.part('disable',fn);
        this.end=[];
    }
}

class Finder {
    constructor(h) {
        h.clean(()=>this.dialog?.destroy());
        h.bind('hexane-search',()=>this.open());
    }
    open() {
        if (this.dialog) return;
        const dialog=this.dialog=new ModalDialog.ModalDialog({styleClass:'hx-finder',destroyOnClose:true});
        dialog.connect('destroy',()=>{this.dialog=null;});
        const entry=new St.Entry({style_class:'hx-entry',can_focus:true,x_expand:true,hint_text:'Search applications…'});
        entry.set_primary_icon(new St.Icon({icon_name:'system-search-symbolic',icon_size:19}));
        const list=new St.BoxLayout({vertical:true,style_class:'hx-results'});
        dialog.contentLayout.add_child(entry);
        dialog.contentLayout.add_child(list);
        const system=Shell.AppSystem.get_default();
        const apps=system.get_installed().filter(i=>i.should_show() && i.get_id()).map(i=>({
            id:i.get_id(),name:i.get_display_name()||i.get_name(),icon:i.get_icon(),
            tags:(i.get_keywords?.()??[]).join(' ').toLowerCase(),
        })).sort((a,b)=>a.name.localeCompare(b.name));
        let rows=[],idx=0;
        const select=n=>{
            if (!rows.length) return;
            rows[idx].button.remove_style_pseudo_class('selected');
            idx=(n+rows.length)%rows.length;
            rows[idx].button.add_style_pseudo_class('selected');
        };
        const run=id=>{
            dialog.close();
            system.lookup_app(id)?.activate();
        };
        const update=()=>{
            const q=entry.get_text().trim().toLowerCase();
            list.destroy_all_children();
            idx=0;
            rows=[];
            const matches=apps.filter(a=>a.name.toLowerCase().includes(q)||a.tags.includes(q)||a.id.toLowerCase().includes(q))
                .sort((a,b)=>Number(b.name.toLowerCase().startsWith(q))-Number(a.name.toLowerCase().startsWith(q)));
            for (const a of matches.slice(0,6)) {
                const line=new St.BoxLayout({style_class:'hx-result-line'});
                line.add_child(new St.Icon({gicon:a.icon??Gio.ThemedIcon.new('application-x-executable'),icon_size:27}));
                line.add_child(new St.Label({text:a.name,y_align:Clutter.ActorAlign.CENTER}));
                const button=new St.Button({child:line,style_class:'hx-result',x_expand:true,x_align:Clutter.ActorAlign.FILL});
                button.connect('clicked',()=>run(a.id));
                list.add_child(button);
                rows.push({id:a.id,button});
            }
            if (!rows.length) list.add_child(new St.Label({text:'No matching apps',style_class:'hx-note'}));
            select(0);
        };
        entry.clutter_text.connect('text-changed',update);
        entry.clutter_text.connect('activate',()=>{if (rows.length) run(rows[idx].id);});
        entry.clutter_text.connect('key-press-event',(_t,event)=>{
            const k=event.get_key_symbol();
            if (k===Clutter.KEY_Escape) dialog.close();
            else if (k===Clutter.KEY_Down) select(idx+1);
            else if (k===Clutter.KEY_Up) select(idx-1);
            else return Clutter.EVENT_PROPAGATE;
            return Clutter.EVENT_STOP;
        });
        dialog.setInitialKeyFocus(entry.clutter_text);
        update();
        if (!dialog.open()) dialog.destroy();
    }
}
class Drop {
    constructor(h) {
        this.h=h;
        h.bind('hexane-drop',()=>this.open());
        h.hook(global.window_manager,'map',(_wm,a)=>{
            const w=a?.meta_window,m=Main.layoutManager.primaryMonitor;
            if (!m || !this.proc || w?.get_title()!=='Hexane QuickDrop' ||
                String(w.get_pid())!==this.proc.get_identifier()) return;
            const r=w.get_frame_rect();
            w.move_frame(true,m.x+Math.round((m.width-r.width)/2),m.y);
            a.translation_y=-r.height;
            a.ease({translation_y:0,duration:240,mode:Clutter.AnimationMode.EASE_OUT_CUBIC});
        });
        // Use actual drag events. No idle polling or permanent invisible drop target.
        const monitor={
            dragMotion:event=>{
                const m=Main.layoutManager.primaryMonitor;
                if (m && !this.proc && !Main.overview.visible && !Main.sessionMode.isLocked &&
                        !m.inFullscreen && event.y>=m.y && event.y<m.y+18 &&
                        Math.abs(event.x-m.x-m.width/2)<Math.min(275,m.width*.26)) {
                    const cls=global.display.focus_window?.get_wm_class()??'';
                    if (/nautilus|nemo|thunar|dolphin|files|pcmanfm|desktopicons|ding/i.test(cls))
                        h.part('drop',()=>this.open());
                }
                return DND.DragMotionResult.CONTINUE;
            },
        };
        DND.addDragMonitor(monitor);
        h.clean(()=>DND.removeDragMonitor(monitor));
    }
    open() {
        if (this.proc || Main.sessionMode.isLocked) return;
        this.proc=this.h.python('drop.py',[],()=>{this.proc=null;});
    }
}

export default class Lunar extends Extension {
    enable() {
        const h=this._session=new Session(this);
        h.later(450,()=>Main.extensionManager?.lookup?.('lunar-perseids@hexane.local')?.stateObj?.reschedule?.());
        if (h.settings.get_boolean('panel')) h.part('panel',()=>new Panel(h));
        h.part('glass',()=>new Glass(h));
        h.part('desk',()=>new Desk(h));
        if(h.options.pulse && Main.panel.statusArea.quickSettings?.addExternalIndicator)h.part('PULSE',()=>lunarPulse(h));
        if(Gio.Settings)h.part('wallpaper',()=>lunarAppearance(h));
        if(h.options.spring)h.part('motion',()=>lunarMotion(h));
        h.part('finder',()=>new Finder(h));
        if (h.settings.get_boolean('drop')) h.part('drop',()=>new Drop(h));
        h.part('settings',()=>{
            const file=Gio.File.new_for_path(h.prefPath);
            const watch=file.get_parent().monitor_directory(Gio.FileMonitorFlags.NONE,h.cancel);
            h.clean(()=>watch.cancel());
            let pending=0;
            h.hook(watch,'changed',(_m,a,b)=>{
                if (!a?.equal(file) && !b?.equal(file)) return;
                if (pending) h.forget(pending);
                pending=h.later(220,()=>{
                    if (this._session!==h) return;
                    this.disable();
                    this.enable();
                });
            });
            GLib.file_set_contents(GLib.get_user_runtime_dir()+'/hexane-settings-applied',h.options.token||'ready');
        });
    }
    disable() {
        this._session?.close();
        this._session=null;
    }
}
