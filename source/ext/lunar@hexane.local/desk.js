import St from 'gi://St';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Media} from './media.js';

export function condition(code) {
    if (code === 0) return ['weather-clear-symbolic', 'Clear'];
    if (code < 3) return ['weather-few-clouds-symbolic', 'Partly cloudy'];
    if (code === 3) return ['weather-overcast-symbolic', 'Overcast'];
    if (code < 50) return ['weather-fog-symbolic', 'Fog'];
    if (code < 60) return ['weather-showers-scattered-symbolic', 'Drizzle'];
    if (code < 70) return ['weather-showers-symbolic', 'Rain'];
    if (code < 80 || code === 85 || code === 86) return ['weather-snow-symbolic', 'Snow'];
    if (code < 90) return ['weather-showers-symbolic', 'Showers'];
    return ['weather-storm-symbolic', 'Storms'];
}
export function band(v) {
    if (v == null) return ['Unavailable','#9aa2b1'];
    if (v <= 50) return ['Good','#81e1ae'];
    if (v <= 100) return ['Moderate','#ffd97c'];
    if (v <= 150) return ['Sensitive groups at risk','#ffac73'];
    if (v <= 200) return ['Unhealthy','#ff787e'];
    if (v <= 300) return ['Very unhealthy','#e4a0f5'];
    return ['Hazardous','#fe86b7'];
}
const mid = Clutter.ActorAlign.CENTER;
const label = (text,cls='') => new St.Label({text,style_class:cls,y_align:mid});
const row = (cls='') => new St.BoxLayout({style_class:cls,x_align:mid});
const icon = name => new St.Icon({icon_name:name,icon_size:17,y_align:mid});
function button(child, name, cb, cls='hx-click') {
    const b = new St.Button({child, accessible_name:name, style_class:cls,can_focus:true,x_align:mid});
    b.connect('clicked',cb);
    return b;
}
function old(d) {
    return !d || Math.abs(Date.now()/1000-d.stamp)>5400;
}
export class Desk {
    constructor(host) {
        this.h=host;
        this.data={};
        this.mode='';
        
        this.root=new St.BoxLayout({vertical:true,style_class:'hx-desk',visible:false});
        this.date=label('','hx-date');
        this.clock=label('','hx-hour');
        this.clock.x_align=mid;
        if (host.options?.size) this.clock.set_style('font-size: '+host.options.size+'px;');
        this.root.add_child(button(this.date,'Calendar',()=>{
            this.expand('');
            Main.panel.statusArea.dateMenu?.menu?.toggle();
        },'hx-datebtn'));
        this.root.add_child(button(this.clock,'Open calendar and agenda',()=>{
            this.expand('');
            Main.panel.statusArea.dateMenu?.menu?.toggle();
        },'hx-hour-button'));
        this.sky=row('hx-sky');
        const temp=row('hx-weather');
        temp.add_child(label('Gurugram','hx-city'));
        this.glyph=icon('weather-few-clouds-symbolic');
        temp.add_child(this.glyph);
        this.temp=label('—');
        temp.add_child(this.temp);
        this.sky.add_child(button(temp,'Five day forecast',()=>this.expand('weather')));
        this.sky.add_child(new St.Widget({style_class:'hx-sep',y_align:mid}));
        const air=row('hx-weather');
        this.dot=new St.Widget({style_class:'hx-dot',y_align:mid});
        this.air=label('US AQI —');
        air.add_child(this.dot);
        air.add_child(this.air);
        this.sky.add_child(button(air,'US AQI history',()=>this.expand('air')));
        this.sky.visible=host.settings.get_boolean('weather');
        this.root.add_child(this.sky);
        this.detail=new St.BoxLayout({vertical:true,style_class:'hx-detail',x_align:mid,visible:false});
        this.root.add_child(this.detail);
        Main.layoutManager.addChrome(this.root,{affectsInputRegion:true,affectsStruts:false,trackFullscreen:true});
        host.clean(()=>{ Main.layoutManager.removeChrome(this.root); this.root.destroy(); });
        const appearance=new Gio.Settings({schema_id:'org.gnome.desktop.interface'});
        const syncDay=()=>{
            if(appearance.get_string('color-scheme')==='prefer-dark')
                this.root.remove_style_class_name('hx-lunar-light-scheme');
            else this.root.add_style_class_name('hx-lunar-light-scheme');
        };
        host.hook(appearance,'changed::color-scheme',syncDay);
        syncDay();
        host.hook(Main.overview,'showing',()=>{this.root.hide();this.expand('');});
        host.hook(Main.overview,'hidden',()=>this.place());
        host.hook(Main.layoutManager,'monitors-changed',()=>this.place());
        host.hook(global.display,'notify::focus-window',()=>{if (this.mode) this.expand('');this.place();});
        host.hook(global.workspace_manager,'active-workspace-changed',()=>this.place());
        this.errors={};
        this.retry=0;
        this.clickId=0;
        host.clean(()=>this.watchOutside(false));
        const queue=()=>{
            if (this.queued) return;
            this.queued=true;
            host.later(115,()=>{this.queued=false;this.place();});
        };
        for (const sig of ['map','destroy','minimize','unminimize','size-changed'])
            host.hook(global.window_manager,sig,queue);
        for (const sig of ['grab-op-end','in-fullscreen-changed','workareas-changed'])
            host.hook(global.display,sig,queue);
        host.hook(Main.layoutManager,'startup-complete',()=>this.place());
        const minute=()=>{
            this.tick();
            host.later(60050-Date.now()%60000,minute);
        };
        minute();
        if (this.sky.visible) {
            this.fetch();
            host.hook(Gio.NetworkMonitor?.get_default?.(),'network-changed',(_net,on)=>{
                if (on && this.retry && !this.waiting) this.scheduleSky(2800);
            });
        }
        if (host.settings.get_boolean('media'))
            host.part('media',()=>{this.music=new Media(host,this.root,()=>this.place());});
        if(host.options?.studyFocus!==false)host.part('study desktop',()=>this.connectStudy());
        for(const a of [this.sky,this.detail,this.music?.card])this.highlight(a);
    }
    connectStudy(){
        const h=this.h;
        const manager=Main.extensionManager;
        if(!manager?.lookup)return;
        this.focusInfo=row('hx-focus');
        this.focusText=label('Study Shield');
        this.focusInfo.add_child(icon('security-high-symbolic'));
        this.focusInfo.add_child(this.focusText);
        this.focusInfo.hide();
        this.root.add_child(this.focusInfo);
        let tile=null,remove=null;
        const sync=()=>{
            const snap=tile?._snapshot;
            const active=!!snap?.active;
            this.studying=active;
            this.focusInfo.visible=active;
            if(active){
                this.focusText.text='Study Shield  ·  '+(tile.subtitle??'Active');
                this.expand('');
            }
            this.sky.visible=!active&&h.settings.get_boolean('weather');
            if(this.music){
                if(active){this.music.card.hide();this.music.stopMeter();}
                else if(h.focus)this.music.queue();
            }
            h.focus=active;
            this.place();
        };
        const bind=()=>{
            const t=manager.lookup('study-shield-entry@hexane.local')?.stateObj?._indicator?.quickSettingsItems?.[0];
            if(t===tile)return;
            remove?.();remove=null;tile=t;
            if(t){
                const a=t.connect('notify::subtitle',()=>h.part('focus update',sync));
                const b=t.connect('destroy',()=>{remove=null;tile=null;h.later(100,sync);});
                remove=()=>{t.disconnect(a);t.disconnect(b);};
            }
            sync();
        };
        h.clean(()=>remove?.());
        h.hook(manager,'extension-state-changed',()=>h.later(150,bind));
        bind();
    }
    fade(covered){
        const root=this.root;
        if(this.h.options?.fade===false||!root.remove_all_transitions||St.Settings?.get?.()?.enable_animations===false){
            root.visible=!covered;return;
        }
        if(this.covered===covered && (covered||root.visible))return;
        this.covered=covered;
        root.remove_all_transitions();
        if(covered && !root.visible)return;
        if(!covered&&!root.visible){root.opacity=0;root.translation_y=-7;root.show();}
        root.ease({opacity:covered?0:255,translation_y:covered?-7:0,duration:covered?130:225,
            mode:Clutter.AnimationMode.EASE_OUT_QUAD,onComplete:()=>{
                if(covered&&this.covered&&!this.h.cancel.is_cancelled())root.hide();
            }});
    }
    highlight(widget){
        if(!widget || !widget.add_style_class_name || this.h.options?.highlights===false)return;
        this.h.hook(widget,'enter-event',()=>{widget.add_style_class_name('hx-hover');return Clutter.EVENT_PROPAGATE;});
        this.h.hook(widget,'leave-event',()=>{widget.remove_style_class_name('hx-hover');return Clutter.EVENT_PROPAGATE;});
    }
    watchOutside(on) {
        if (!on && this.clickId) {
            global.stage.disconnect(this.clickId);
            this.clickId=0;
        }
        if (on && !this.clickId) this.clickId=global.stage.connect('captured-event',(_s,e)=>{
            const type=e.type();
            if (type===Clutter.EventType.BUTTON_PRESS || type===Clutter.EventType.TOUCH_BEGIN) {
                const target=global.stage.get_event_actor?.(e)??e.get_source?.()??global.stage;
                if (!this.root.contains(target)) this.expand('');
            } else if (type===Clutter.EventType.KEY_PRESS && e.get_key_symbol()===Clutter.KEY_Escape)
                this.expand('');
            return Clutter.EVENT_PROPAGATE;
        });
    }
    place() {
        const m=Main.layoutManager.primaryMonitor;
        if (!m || Main.overview.visible || Main.sessionMode.isLocked || m.inFullscreen) {
            this.covered=null;this.root.hide();
            return;
        }
        const [,width]=this.root.get_preferred_width(-1);
        const [,height]=this.root.get_preferred_height(width);
        const w=Math.ceil(width), h=Math.ceil(height);
        const x=m.x+Math.round((m.width-w)/2);
        const y=m.y+Math.round(m.height*(this.h.options?.top??11)/200);
        const ws=global.workspace_manager.get_active_workspace();
        const covered=global.get_window_actors().some(a=>{
            const win=a.meta_window;
            if (!win || !a.visible || !win.located_on_workspace(ws) || !win.showing_on_its_workspace() ||
                    [Meta.WindowType.DESKTOP,Meta.WindowType.DOCK].includes(win.get_window_type())) return false;
            if (win.skip_taskbar && /desktopicons|rastersoft\.ding|^ding$/i.test(win.get_wm_class?.()??'')) return false;
            if(this.h.options?.fade && !win.skip_taskbar && win.get_monitor?.()===m.index &&
               [Meta.WindowType.NORMAL,Meta.WindowType.DIALOG,Meta.WindowType.MODAL_DIALOG].includes(win.get_window_type()))return true;
            const r=win.get_frame_rect();
            return r.x<x+w && r.x+r.width>x && r.y<y+h && r.y+r.height>y;
        });
        if (this.root.x!==x || this.root.y!==y) this.root.set_position(x,y);
        this.fade(covered);
        if (covered && this.mode) {
            this.mode='';
            this.watchOutside(false);
            this.detail.hide();
        }
    }
    tick() {
        const t=GLib.DateTime.new_now_local();
        const text=t.format(this.h.options?.twelve?'%I:%M %p':'%H:%M');
        if (this.current !== text) {
            if (this.current && this.root.visible) {
                this.clock.opacity=95;
                this.clock.translation_y=5;
                this.clock.ease({opacity:255,translation_y:0,duration:320,mode:Clutter.AnimationMode.EASE_OUT_QUAD});
            }
            this.current=text;
            this.clock.text=text;
            this.date.text=t.format('%A, %e %B').replace(/  +/g,' ').toUpperCase().split('').join('\u2009');
            this.updateSky();
        }
        this.place();
    }
    scheduleSky(delay) {
        this.h.forget(this.skyTimer);
        this.skyTimer=this.h.later(delay,()=>{this.skyTimer=0;this.fetch();});
    }
    fetch() {
        if (this.waiting) return;
        this.h.forget(this.skyTimer);
        this.waiting=true;
        this.updateSky();
        let done=false,proc;
        const finish=out=>{
            if (done) return;
            done=true;
            this.h.forget(this.skyDeadline);
            this.waiting=false;
            let payload={};
            try {payload=JSON.parse(out)??{};} catch (_) {}
            this.errors=payload.errors??{};
            let missing=false;
            for (const key of ['weather','air']) {
                if (payload[key]) this.data[key]=payload[key];
                else if (this.data[key]) this.data[key].failed=true;
                if (!payload[key] || payload[key].failed) missing=true;
            }
            const seconds=[20,60,180,600,900];
            let wait=900;
            if (missing) {
                wait=seconds[Math.min(this.retry,seconds.length-1)];
                this.retry++;
                if (Object.values(this.errors).includes('HTTP 429')) wait=900;
            } else this.retry=0;
            this.scheduleSky(wait*1000);
            this.updateSky();
            this.place();
        };
        this.skyDeadline=this.h.later(18000,()=>{
            try {proc?.force_exit();} catch (_) {}
            finish('');
        });
        try {proc=this.h.python('sky.py',[],finish);} catch (_) {finish('');}
    }
    updateSky() {
        const {weather:w,air:a}=this.data;
        const suffix=d=>(old(d)||d.failed)?' · stale':'';
        const fallback=this.waiting?'Updating…':'Unavailable';
        if (w) {
            const [glyph,desc]=condition(w.code);
            this.glyph.icon_name=glyph;
            this.temp.text=w.temp+'°C  '+desc+suffix(w);
        } else {
            this.glyph.icon_name='weather-few-clouds-symbolic';
            this.temp.text=fallback;
        }
        this.dot.set_style('background-color: '+band(a?.aqi)[1]+';');
        this.air.text=a?'US AQI '+a.aqi+suffix(a):'US AQI '+(this.waiting?'…':'unavailable');
        if (this.mode) this.render();
    }
    expand(mode) {
        this.mode=mode===this.mode?'':mode;
        this.watchOutside(!!this.mode);
        this.detail.visible=!!this.mode;
        if (this.mode) {
            this.render();
            this.detail.opacity=0;
            this.detail.translation_y=-6;
            this.detail.ease({opacity:255,translation_y:0,duration:190,mode:Clutter.AnimationMode.EASE_OUT_QUAD});
        }
        this.place();
    }
    render() {
        const d=this.data[this.mode], air=this.mode==='air';
        const box=this.detail;
        box.destroy_all_children();
        const h=row('hx-detail-row');
        const heading=label(air?'Air quality   ·   Last 24 hours':'Gurugram   ·   Five days','hx-head');
        heading.x_expand=true;
        h.add_child(heading);
        h.add_child(button(icon('window-close-symbolic'),'Close',()=>this.expand(''),'hx-close'));
        box.add_child(h);
        if (!d || d.failed || (!air && !d.days?.length)) {
            const reason=this.errors?.[this.mode]??(d?'Details unavailable':'No data');
            box.add_child(button(label(this.waiting?'Updating…':reason+'   ·   Retry'),'Retry',()=>this.fetch()));
            if (!d) return;
        }
        if (air) {
            const [desc,color]=band(d.aqi);
            const summary=label('US AQI '+d.aqi+'    '+desc,'hx-summary');
            summary.set_style('color: '+color+';');
            box.add_child(summary);
            const chart=row('hx-chart');
            const samples=d.series.filter(Number.isFinite);
            const peak=samples.length?Math.max(...samples):null;
            const max=Math.max(50,peak);
            for (const v of d.series) {
                const bar=new St.Widget({style_class:'hx-bar',y_align:Clutter.ActorAlign.END,
                    accessible_name:v==null?'Missing':String(v)});
                bar.set_style('background-color: '+band(v)[1]+'; height: '+(v==null?2:Math.max(4,Math.round(68*v/max)))+'px;');
                chart.add_child(bar);
            }
            box.add_child(chart);
            const range=row('hx-detail-row');
            const left=label('23 h ago','hx-note');
            left.x_expand=true;
            range.add_child(left);
            range.add_child(label('Peak '+(peak??'—')+'     ·     '+d.time+' IST','hx-note'));
            box.add_child(range);
        } else {
            for (const [index,[day,code,lo,hi]] of (d.days??[]).entries()) {
                const line=row('hx-detail-row');
                const [ic,desc]=condition(code);
                line.add_child(label(index===0?'Today':day,'hx-day'));
                line.add_child(icon(ic));
                const name=label(desc,'hx-desc');
                name.x_expand=true;
                line.add_child(name);
                line.add_child(label(lo+'°   '+hi+'°','hx-range'));
                box.add_child(line);
            }
        }
        box.add_child(label((old(d)||d.failed?'Stale   ·   ':'')+(air?'Open-Meteo  /  CAMS  ·  Modelled':'Open-Meteo  ·  Forecast')+'  ·  '+d.time+' IST','hx-note'));
    }
}
