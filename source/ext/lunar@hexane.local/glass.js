import Gio from 'gi://Gio';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';
import Meta from 'gi://Meta';
import Mtk from 'gi://Mtk';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

function rect(a) {
    const [x,y]=a.get_transformed_position();
    const [w,h]=a.get_transformed_size();
    return {x:Math.round(x),y:Math.round(y),w:Math.round(w),h:Math.round(h)};
}
function frame(a,x,y,w,h) {
    if (a.x!==x||a.y!==y) a.set_position(x,y);
    if (a.width!==w||a.height!==h) a.set_size(w,h);
}
function top(a) {
    while (a?.get_parent() && a.get_parent()!==Main.uiGroup) a=a.get_parent();
    return a?.get_parent()===Main.uiGroup?a:null;
}
function safely(fn) {try {fn();} catch (_) {}}
function tween(a,props,ms=180) {
    a.ease({...props,duration:ms,mode:Clutter.AnimationMode.EASE_OUT_QUAD});
}
// Group native controls by their screen coordinates. No app IDs or positions are assumed.
export function clusters(nodes,monitor) {
    const arr=nodes.slice().sort((a,b)=>a.x-b.x);
    if (arr.length<3) return null;
    let right=arr[0].x+arr[0].w;
    const gaps=[];
    for (let i=1;i<arr.length;i++) {
        const gap=arr[i].x-right;
        if (gap>=Math.max(42,monitor.width*.04)) gaps.push({i,gap});
        right=Math.max(right,arr[i].x+arr[i].w);
    }
    if (gaps.length<2) return null;
    const [a,b]=gaps.sort((x,y)=>y.gap-x.gap).slice(0,2).map(g=>g.i).sort((a,b)=>a-b);
    const bins=[arr.slice(0,a),arr.slice(a,b),arr.slice(b)];
    return bins.map(bin=>{
        const l=bin[0].x, r=Math.max(...bin.map(o=>o.x+o.w));
        const x=Math.max(monitor.x+4,l-16);
        return {x,w:Math.min(monitor.x+monitor.width-4,r+16)-x};
    });
}
function panelControls(panel,monitor,ignore) {
    const nodes=[],apps=[];
    const py=rect(panel);
    function scan(a,depth=0,app=null,button=null) {
        if (depth>16 || !a || !a.mapped || !a.visible || !a.opacity) return;
        const delegate=a._delegate;
        const candidate=delegate?.app??a.app??a._app??delegate?._app;
        if (typeof candidate?.get_id==='function') app=candidate;
        if (a.reactive && (a.track_hover || a instanceof St.Button)) button=a;
        if (a instanceof St.Icon || a instanceof St.Label || (a.get_style_class_name?.()??'').includes('workspace-dot')) {
            const q=rect(a);
            if (q.w>1 && q.h>1 && q.y+q.h>py.y && q.y<py.y+py.h && q.x>=monitor.x-8 &&
                q.x+q.w<monitor.x+monitor.width+8 && q.w<monitor.width*.25) {
                nodes.push(q);
                if (a instanceof St.Icon && q.h>=19 && q.w>=19 && button && (app ||
                    (q.x>monitor.x+.16*monitor.width && q.x<monitor.x+.84*monitor.width)))
                    apps.push({icon:a,button,app,q});
            }
        }
        for (const c of a.get_children()) if (c!==ignore) scan(c,depth+1,app,button);
    }
    scan(panel);
    return {nodes,apps};
}
const transparent='background-color: transparent; background-image: none; background-gradient-start: transparent; background-gradient-end: transparent; border-color: transparent; box-shadow: none;';
function openOnDesktop(w,ws,m) {
    if (!w || w.minimized || !w.located_on_workspace(ws) || !w.showing_on_its_workspace()) return false;
    const kind=w.get_window_type();
    if (![Meta.WindowType.NORMAL,Meta.WindowType.DIALOG,Meta.WindowType.MODAL_DIALOG,Meta.WindowType.UTILITY].includes(kind)) return false;
    if (w.is_override_redirect?.() || /desktopicons|rastersoft\.ding|^ding$|^xfdesktop$/i.test(w.get_wm_class?.()??'')) return false;
    if (w.skip_taskbar && kind===Meta.WindowType.NORMAL && !w.get_transient_for?.()) return false;
    return w.get_monitor()===m.index;
}

class Morph {
    constructor(base) {
        this.opts={};this.t=0;
        this.target=null;
        this.groups=null;
        this.blocks=Array.from({length:3},()=>{
            const block=new St.Widget({reactive:false,visible:false,style_class:'hx-section'});
            base.add_child(block);
            return block;
        });
        this.area=base;
    }
    paint() {
        this.layout();
        this.onLayout?.();
    }
    layout() {
        const w=this.width,h=this.height,t=this.t,g=this.groups;
        if (!g || t>=1) {
            const [first,b,c]=this.blocks;
            b.hide();c.hide();
            frame(first,0,0,w,h);
            const joined='border-radius: 0px; border-width: 0px;'+(this.opts.joined && this.opts.joined!==80?' background-color: rgba(14,16,22,'+(this.opts.joined/100)+');':'');
            if (first.get_style()!==joined) first.set_style(joined);
            first.show();
            return;
        }
        // At 125% scale, 48 stage units are 60 physical pixels.
        const bottom=this.room?Math.round(h*(10-((this.opts.height??48)-48)/2)/52*(1-t)):Math.round(Math.min(6,h*.09)*(1-t));
        const extra=this.room?Math.round(h*(6+((this.opts.height??48)-48)/2)/52*(1-t)):0;
        const gap=this.room?0:bottom;
        const depth=h+extra-gap-bottom;
        const alpha=(((this.opts.joined??80)*t+(this.opts.opacity??(this.room?72:80))*(1-t))/100).toFixed(3);
        const edges=[0,(g[0].x+g[0].w+g[1].x)/2,(g[1].x+g[1].w+g[2].x)/2,w];
        this.blocks.forEach((block,i)=>{
            const l=Math.round(g[i].x*(1-t)+edges[i]*t);
            const r=Math.round((g[i].x+g[i].w)*(1-t)+edges[i+1]*t);
            const radius=Math.round(Math.min((depth)/2,(r-l)/2)*(1-t));
            frame(block,l,gap,Math.max(1,r-l),depth);
            const style='background-color: rgba(14,16,22,'+alpha+'); border-radius: '+radius+'px; border: 1px solid rgba(234,239,250,'+(0.22*(1-t)).toFixed(3)+');';
            if (block.get_style()!==style) block.set_style(style);
            block.show();
        });
    }
    stop() {
        if (this.line) {
            const timeline=this.line;
            this.line=null;
            timeline.stop();
        }
    }
    set(groups,w,h,merged) {
        this.width=w;this.height=h;
        if (groups) this.groups=groups;
        const goal=merged?1:0;
        if (goal===this.target) {this.paint();return;}
        const start=this.t;
        this.stop();
        const instant=this.target===null || !this.groups || Math.abs(goal-start)<0.005 ||
            St.Settings?.get?.()?.enable_animations===false;
        this.target=goal;
        if (instant) {this.t=goal;this.paint();return;}
        try {
            const line=this.line=new Clutter.Timeline({actor:this.area,duration:Math.max(95,Math.round((this.opts.speed??320)*Math.abs(goal-start)))});
            line.connect('new-frame',()=>{
                if (this.line!==line) return;
                const u=line.get_progress();
                this.t=start+(goal-start)*u*u*(3-2*u);
                this.paint();
            });
            line.connect('completed',()=>{
                if (this.line!==line) return;
                this.line=null;
                this.t=goal;
                this.paint();
            });
            line.start();
        } catch (_) {this.stop();this.t=goal;this.paint();}
    }
}

export class Panel {
    constructor(h) {
        this.h=h;
        this.styles=new Map();
        this.icons=new Map();
        this.base=new St.Widget({reactive:false,visible:false,clip_to_allocation:true,layout_manager:new Clutter.FixedLayout()});
        this.direct=new Map();
        this.note('waiting for panel');
        this.morph=new Morph(this.base);
        this.morph.opts=h.options??{};
        this.morph.onLayout=()=>{this.lift();this.allocate();};
        this.closing=new WeakSet();
        this.center=null;

        h.clean(()=>{
            this.morph.stop();
            this.restore();
            for (const stop of [...this.icons.values()]) safely(stop);
            for (const a of [...this.direct.keys()]) this.unwatch(a);
            this.base.destroy();
            delete Main.panel._lunarPanelStatus;
        });
        h.hook(Main.overview,'showing',()=>this.update());
        h.hook(Main.overview,'hidden',()=>this.update());
        h.hook(global.display,'notify::focus-window',()=>this.soon());
        h.hook(global.workspace_manager,'active-workspace-changed',()=>this.soon());
        for (const sig of ['map','destroy','size-change','unminimize','minimize'])
            h.hook(global.window_manager,sig,(_wm,actor)=>{
                if (sig==='destroy' && actor?.meta_window) this.closing.add(actor.meta_window);
                if (sig==='map' && actor?.meta_window?.get_window_type()===Meta.WindowType.NORMAL)
                    this.launching=Shell.WindowTracker.get_default().get_window_app(actor.meta_window)?.get_id();
                this.soon();
                this.h.forget(this.settle);
                this.settle=this.h.later(390,()=>this.soon());
            });
        for (const sig of ['window-entered-monitor','window-left-monitor','grab-op-end'])
            h.hook(global.display,sig,()=>this.soon());
        h.hook(Main.layoutManager,'monitors-changed',()=>this.soon());
        h.hook(Main.layoutManager,'startup-complete',()=>this.soon());
        h.hook(global.display,'in-fullscreen-changed',()=>this.soon());
        for (const sig of ['child-added','child-removed']) h.hook(Main.panel,sig,()=>this.soon());
        h.hook(Main.panel,'notify::allocation',()=>this.soon());
        h.hook(Main.panel,'notify::mapped',()=>this.soon());
        h.hook(Main.panel,'notify::style',()=>this.soon());
        h.hook(Shell.AppSystem.get_default(),'app-state-changed',()=>this.soon());
        h.hook(Shell.WindowTracker.get_default(),'notify::focus-app',()=>this.soon());
        h.later(1800,()=>this.soon());
        h.later(6000,()=>this.soon());
        this.soon();
    }
    soon() {
        if (this.scheduled) return;
        this.scheduled=true;
        this.h.later(25,()=>{this.scheduled=false;try {this.update();} catch(e){this.base.hide();this.note(String(e.message).slice(0,140));}});
    }
    unwatch(a) {
        const v=this.direct.get(a);
        if (!v) return;
        this.direct.delete(a);
        for (const id of v.ids) safely(()=>a.disconnect(id));
        if (v.clone) safely(()=>v.clone.destroy());
        if (v.strip) safely(()=>v.strip.destroy());
        if (v.lifted!=null) safely(()=>{if (a.translation_y===v.lifted) a.translation_y=v.originalY;});
        if (v.applied!=null) safely(()=>{if(a.translation_x===v.applied) a.translation_x=v.origin;});
    }
    directLayout(panel,r,m) {
        const children=panel.get_children().filter(a=>a!==this.base);
        for(const a of this.direct.keys()) if (!children.includes(a)) this.unwatch(a);
        const slots=[];
        for (const a of children) {
            const w=Math.round(a.width), x=Math.round(a.x);
            if (!a.visible || !a.mapped || !a.opacity || w<1 || w>r.w*.85 || a.height<1) continue;
            slots.push({a,x,w});
        }
        slots.sort((a,b)=>a.x-b.x);
        const groups=[];
        for (const slot of slots) {
            let g=groups.at(-1);
            if (!g || slot.x-g.end>Math.max(18,r.h*.56)) {
                g={x:slot.x,end:slot.x,items:[]};
                groups.push(g);
            }
            g.end=Math.max(g.end,slot.x+slot.w);
            g.items.push(slot);
        }
        // Stock Zorin may place the app strip flush against the launcher.
        // Split only a positively identified strip with room to centre it.
        if (groups.length===2) {
            const [start,tray]=groups;
            const appStrip=(a,depth=0)=>depth<5 && (
                ['zorintaskbarTaskbar','zorintaskbarScrollview'].includes(a.name) ||
                (a.get_children?.()??[]).some(c=>appStrip(c,depth+1)));
            const strip=start.items.at(-1);
            if(start.items.length>1 && appStrip(strip.a)) {
                const rest=start.items.slice(0,-1);
                const end=Math.max(...rest.map(s=>s.x+s.w));
                const x=(r.w-strip.w)/2;
                if(end<=strip.x && x>end+30 && x+strip.w<tray.x-30) {
                    groups.splice(0,1,{x:start.x,end,items:rest},
                        {x:strip.x,end:strip.x+strip.w,items:[strip]});
                }
            }
        }
        if (groups.length!==3 || groups[0].x>r.h || groups[2].end<r.w-r.h) return null;
        const [left,mid,right]=groups;
        const shift=Math.round((r.w-mid.end-mid.x)/2);
        const dx=mid.x+shift>left.end+30 && mid.end+shift<right.x-30 ? shift : 0;
        for (const slot of slots) {
            const a=slot.a;
            let v=this.direct.get(a);
            if (!v) {
                v={ids:[],clone:null,originalY:a.translation_y??0,origin:a.translation_x??0,applied:null};
                this.direct.set(a,v);
                for(const sig of ['notify::allocation','notify::mapped','notify::visible'])
                    safely(()=>v.ids.push(a.connect(sig,()=>this.soon())));
                safely(()=>v.ids.push(a.connect('destroy',()=>{this.unwatch(a);this.soon();})));
            }
            v.middle=mid.items.includes(slot);
            const offset=v.middle?dx:0;
            const target=v.origin+offset;
            if (v.applied!==null || offset) {
                if (a.translation_x!==target) a.translation_x=target;
                v.applied=target;
            }
        }
        for (const a of [...this.direct.keys()]) if (!slots.some(s=>s.a===a)) this.unwatch(a);
        const pad=Math.min(9,Math.round(r.h*.18));
        const bins=groups.map(g=>{
            const d=g===mid?dx:0;
            const x=Math.max(3,g.x+d-pad);
            return {x,w:Math.min(r.w-3,g.end+d+pad)-x};
        });
        return {slots,bins,dx};
    }
    present(panel,r,m,layout) {
        // Use the actual Zorin control actors as live paint sources. Original
        // actors stay in their parent, receive clicks, and own all indicators.
        const root=Main.layoutManager.uiGroup??Main.uiGroup;
        if (!root) return false;
        let anchor=panel;
        while (anchor.get_parent() && anchor.get_parent()!==root) anchor=anchor.get_parent();
        if (anchor.get_parent()!==root) return false;
        const bg=Main.layoutManager._bgManagers?.[m.index]?.backgroundActor ??
            Main.layoutManager._backgroundGroup;
        if (!bg || !Clutter.Clone || !root.insert_child_above || bg.width<=0 || bg.height<=0) return false;
        if (!this.base.get_parent()) root.insert_child_above(this.base,anchor);
        if(this.above!==anchor) {
            root.set_child_above_sibling(this.base,anchor);
            this.above=anchor;
        }
        frame(this.base,r.x,r.y,r.w,r.h);
        if (this.background!==bg) {
            this.paper?.destroy();
            this.paper=new Clutter.Clone({source:bg,reactive:false});
            this.base.insert_child_at_index(this.paper,0);
            this.background=bg;
        }
        const pos=bg.get_transformed_position();
        frame(this.paper,Math.round(pos[0]-r.x),Math.round(pos[1]-r.y),bg.width,bg.height);
        for(const {a} of layout.slots) {
            const v=this.direct.get(a);
            if (!v.clone) {
                v.clone=new Clutter.Clone({source:a,reactive:false});
                this.base.add_child(v.clone);
            }
            frame(v.clone,Math.round(a.x+(a.translation_x??0)),Math.round(a.y+(a.translation_y??0)),a.width,a.height);
        }
        return true;
    }
    lift() {
        if (!this.morph.room || !this.roomRect) return;
        const r=this.roomRect;
        const open=(1-this.morph.t)*r.h/52;
        const extra=Math.round((6+((this.morph.opts.height??48)-48)/2)*open);
        frame(this.base,r.x,r.y-extra,r.w,r.h+extra);
        if (this.paper && this.paper.visible) this.paper.y=this.paperTop+extra;
        for (const [a,v] of this.direct) {
            // Move the real input actor and its visible copy as a pair.
            const y=v.originalY-Math.round(8*open);
            if (a.translation_y!==y) a.translation_y=y;
            v.lifted=y;
            if (!v.clone) continue;
            v.clone.y=Math.round(a.y+y+extra);
            // Reposition only the native bottom edge. No second running marker.
            const up=Math.round(5*open);
            if (v.middle && up>0 && Math.abs(a.height-r.h)<=1 && a.width>0) {
                const band=Math.round(a.height*6/52);
                const split=a.height-band;
                if (!v.strip) {
                    v.strip=new Clutter.Clone({source:a,reactive:false,visible:false});
                    this.base.add_child(v.strip);
                }
                frame(v.strip,v.clone.x,v.clone.y-up,a.width,a.height);
                v.strip.set_clip(0,split,a.width,band);
                v.clone.set_clip(0,0,a.width,split);
                v.strip.show();
            } else if (v.strip) {
                v.clone.remove_clip();
                v.strip.hide();
            }
        }
    }
    drawDirect(panel,m,r,layout,merged) {
        let painted=false;
        try {painted=this.present(panel,r,m,layout);} catch(e) {this.note('overlay '+e.message);}
        if (!painted) {
            for (const v of this.direct.values()) if (v.clone) {v.clone.destroy();v.clone=null;v.strip?.destroy();v.strip=null;}
            const root=Main.layoutManager.uiGroup??Main.uiGroup;
            let anchor=panel;
            while (anchor.get_parent() && anchor.get_parent()!==root) anchor=anchor.get_parent();
            if (!root || anchor.get_parent()!==root) {this.restore();this.note('no panel parent');return;}
            if (!this.base.get_parent()) root.insert_child_below(this.base,anchor);
            root.set_child_below_sibling(this.base,anchor);
            this.above=null;
            frame(this.base,r.x,r.y,r.w,r.h);
            this.clear(panel);
            if(anchor!==panel) this.clear(anchor);
            if (this.paper) this.paper.hide();
        } else this.paper.show();
        this.roomRect=r;
        this.paperTop=this.paper?.y??0;
        this.morph.room=true;
        this.merged=merged;
        this.morph.set(layout.bins,r.w,r.h,merged);
        this.base.show();
        this.note((painted?'overlay':'underlay')+' '+r.w+'x'+r.h+' dx='+layout.dx+' '+(merged?'joined':'split'));
        // Hover is strictly optional. Failure to identify an icon never hides the bar.
        this.h.part('optional hover',()=>{
            const {apps}=panelControls(panel,m,this.base);
            for(const item of apps) this.watch(item);
            if(this.h.options?.targets && apps.length){
                if(this.iconJob)this.h.forget(this.iconJob);
                this.iconJob=this.h.later(420,()=>{
                    this.iconJob=0;
                    if(!this.base.visible || !this.base.mapped || this.morph.line)return;
                    const found=new Set();
                    for(const {icon,app,button} of apps)safely(()=>{
                        if(!app?.get_windows || !icon.mapped)return;
                        const single=button?.window??button?._delegate?.window;
                        const owner=single?.get_monitor?single:app;
                        if(found.has(owner))return;
                        found.add(owner);
                        const q=rect(icon);
                        if(q.w<12||q.h<12||q.y<r.y-r.h||q.y>r.y+r.h)return;
                        for(const win of (owner===app?app.get_windows():[owner])){
                            if(win.get_monitor()!==m.index||win.skip_taskbar||!win.set_icon_geometry)continue;
                            const [ok,old]=win.get_icon_geometry();
                            if(!ok||!old){
                                win.set_icon_geometry(new Mtk.Rectangle({x:q.x,y:q.y,width:q.w,height:q.h}));
                                continue;
                            }
                            if(Math.abs(old.y-q.y)>r.h*2)continue;
                            if(Math.abs(old.width-q.w)<3 && Math.abs(old.height-q.h)<3 && Math.abs(old.x+old.width/2-q.x-q.w/2)<3 && Math.abs(old.y+old.height/2-q.y-q.h/2)<3)continue;
                            old.x=q.x;old.y=q.y;old.width=q.w;old.height=q.h;
                            win.set_icon_geometry(old);
                        }
                    });
                });
            }
        });
    }
    note(text) {
        if (this.lastNote===text) return;
        this.lastNote=text;
        Main.panel._lunarPanelStatus=text;
        if ((this.notes??0)<8) {this.notes=(this.notes??0)+1;console.info?.('Lunar Zorin / '+text);}
    }
    allocate() {
        if (!this.inside || !this.base.visible || this.allocating) return;
        this.allocating=true;
        try {
            const box=new Clutter.ActorBox();
            box.x1=0;box.y1=0;box.x2=this.inside.width;box.y2=this.inside.height;
            this.base.allocate(box);
        } finally {this.allocating=false;}
    }
    mount(panel,anchor,m,r) {
        // Main.panel has a custom allocation function for the native boxes.
        // A nonreactive first child paints after its background, before all buttons.
        if (!this.base.get_parent() && panel===Main.panel && panel._leftBox &&
            panel._rightBox && Clutter.ActorBox && panel.insert_child_at_index &&
            this.base.allocate && !(panel instanceof St.BoxLayout)) {
            try {
                this.inside=panel;
                panel.insert_child_at_index(this.base,0);
                this.base.show();
                this.allocate();
                this.h.hook(panel,'notify::allocation',()=>this.allocate());
            } catch (_) {
                this.inside=null;
                this.base.get_parent()?.remove_child(this.base);
            }
        }
        if (!this.inside) {
            if (!this.base.get_parent()) Main.uiGroup.insert_child_below(this.base,anchor);
            if (this.anchor!==anchor) Main.uiGroup.set_child_below_sibling(this.base,anchor);
            this.anchor=anchor;
            frame(this.base,m.x,r.y,m.width,r.h);
        }
        if (this.paper) {
            const source=Main.layoutManager._backgroundGroup;
            const [x,y]=source.get_transformed_position();
            frame(this.paper,Math.round(x-m.x),Math.round(y-r.y),source.width||global.stage.width,source.height||global.stage.height);
        }
    }
    resetCenter() {
        const c=this.center;
        if (c) safely(()=>{if (c.actor.translation_x===c.applied) c.actor.translation_x=c.original;});
        this.center=null;
    }
    align(groups,apps,panel,m) {
        if (!groups) {this.resetCenter();return;}
        const g=groups[1];
        const icons=apps.filter(a=>a.q.x>=g.x && a.q.x+a.q.w<=g.x+g.w);
        if (!icons.length) return;
        const offset=Math.round(m.x+(m.width-g.w)/2-g.x);
        if (Math.abs(offset)<2 || g.x+offset<=groups[0].x+groups[0].w+12 ||
                g.x+offset+g.w>=groups[2].x-12) return;
        let candidate=null;
        for (let a=icons[0].button;a && a!==panel;a=a.get_parent()) {
            if (!a.contains || !icons.every(i=>a===i.button || a.contains(i.button))) continue;
            const q=rect(a);
            if (q.w>g.w+90 || q.x<g.x-55 || q.x+q.w>g.x+g.w+55) continue;
            candidate=a;
        }
        if (!candidate) return;
        if (this.center && this.center.actor!==candidate) {this.resetCenter();this.soon();return;}
        const original=this.center?.original??candidate.translation_x;
        const applied=candidate.translation_x+offset;
        this.center={actor:candidate,original,applied};
        candidate.translation_x=applied;
        g.x+=offset;
        for (const item of icons) item.q.x+=offset;
    }
    restore() {
        this.morph.room=false;
        this.roomRect=null;
        this.resetCenter();
        for (const a of [...this.direct.keys()]) this.unwatch(a);
        this.morph.stop();
        this.morph.target=null;
        for (const [a,v] of this.styles) safely(()=>{if(a.get_style()===v.newStyle) a.set_style(v.old);});
        this.styles.clear();
        this.base.hide();
    }
    clear(a) {
        if (!a?.get_style || !a.set_style) return;
        const old=a.get_style();
        const record=this.styles.get(a);
        if ((record && old===record.newStyle) || old?.includes(transparent)) return;
        // If another extension actively controls the same surface, stop fighting over it.
        const now=Date.now();
        const recent=record && now-record.since<2500;
        if (recent && record.count>=2) return;
        const keep=(old??'').split(';').map(x=>x.trim()).filter(x=>x && !/^(background(?:-[a-z-]+)?|border-image|box-shadow|border-color)\s*:/i.test(x));
        const newStyle=[...keep,transparent].join('; ');
        this.styles.set(a,{old,newStyle,since:recent?record.since:now,count:recent?record.count+1:1});
        a.set_style(newStyle);
    }
    watch({icon,button}) {
        if (this.icons.has(icon)) return;
        const [px,py]=icon.get_pivot_point?.()??[0,0];
        const sx=icon.scale_x, sy=icon.scale_y;
        const resize=on=>{
            const factor=on?(Main.extensionManager?.lookup?.('lunar-motion@hexane.local')?.stateObj?.zoom??1.13):1;
            icon.set_pivot_point(.5,.65);
            tween(icon,{scale_x:sx*factor,scale_y:sy*factor},150);
        };
        const enter=button.connect('enter-event',()=>{resize(true);return Clutter.EVENT_PROPAGATE;});
        const leave=button.connect('leave-event',()=>{resize(false);return Clutter.EVENT_PROPAGATE;});
        const stop=(destroyed=false)=>{
            this.icons.delete(icon);
            safely(()=>button.disconnect(enter));
            safely(()=>button.disconnect(leave));
            if (!destroyed) safely(()=>{
                icon.disconnect(dead);
                icon.remove_transition('scale-x'); icon.remove_transition('scale-y');
                icon.scale_x=sx;icon.scale_y=sy;icon.set_pivot_point(px,py);
            });
        };
        const dead=icon.connect('destroy',()=>stop(true));
        this.icons.set(icon,stop);
    }
    update() {
        const m=Main.layoutManager.primaryMonitor;
        if (!m) return;
        let panel=Main.panel;
        if (panel.width<m.width*.75 || !panel.mapped) {
            const candidates=[Main.layoutManager.panelBox,global.zorinTaskbar?.panels?.[0]?.panel,global.dashToPanel?.panels?.[0]?.panel];
            panel=candidates.find(a=>a?.mapped && a.width>=m.width*.75 && a.height<130)??panel;
        }
        if (!panel.mapped || m.inFullscreen || Main.overview.visible || Main.sessionMode.isLocked) {
            this.restore();
            return;
        }
        const r=rect(panel);
        if (panel===Main.panel && r.w>=m.width*.75 && r.h>=24 && r.h<140) {
            const layout=this.directLayout(panel,r,m);
            if (layout) {
                const ws=global.workspace_manager.get_active_workspace();
                const windows=ws.list_windows?.()??global.get_window_actors().map(a=>a.meta_window);
                const joined=windows.some(w=>!this.closing.has(w) && openOnDesktop(w,ws,m));
                this.drawDirect(panel,m,r,layout,joined);
                return;
            }
            if (this.direct.size) {
                this.note('controls resizing');
                return;
            }
        }
        this.note('generic panel '+r.w+'x'+r.h);
        const anchor=top(panel);
        if (!anchor || r.w<m.width*.75 || r.h<24 || r.h>130 ||
             Math.abs(r.y+r.h-m.y-m.height)>18) {this.restore();return;}
        const {nodes,apps}=panelControls(panel,m,this.base);
        if (nodes.length<3) {this.restore();return;}
        const groups=clusters(nodes,m);

        const ws=global.workspace_manager.get_active_workspace();
        const windows=ws.list_windows?.()??global.get_window_actors().map(a=>a.meta_window);
        const merged=windows.some(w=>{
            if (this.closing.has(w) || !openOnDesktop(w,ws,m)) return false;
            const actor=w.get_compositor_private?.();
            return !actor || (actor.visible && actor.opacity!==0);
        });
        this.align(groups,apps,panel,m);
        if (!groups && !merged && !this.morph.groups) {this.restore();return;}
        const h=r.h-Math.min(10,Math.round(r.h*.16)), y=r.y+Math.floor((r.h-h)/2);
        this.mount(panel,anchor,m,r);
        const local=groups?.map(g=>({x:g.x-m.x,w:g.w}));
        this.merged=merged;
        this.morph.set(local,m.width,r.h,merged);

        for (const item of apps) {
            this.h.part('hover',()=>this.watch(item));
            const id=item.app?.get_id();
            if (id && id===this.launching) {
                const icon=item.icon;
                icon.translation_y=3;
                tween(icon,{translation_y:0},245);
            }
        }

        this.launching=null;
        this.base.show();
        const state=(this.inside?'inside':'below')+' native panel, wallpaper='+
            (this.paper?'yes':'no')+', sections='+(local?.length??0)+', mode='+(merged?'rectangle':'floating');
        if (state!==this.lastReport && (this.reports??0)<6) {
            this.lastReport=state;
            this.reports=(this.reports??0)+1;
            console.info?.('Lunar Panel v5 / '+state);
        }
        if (this.inside) {
            this.allocate();
            // Also clear secondary full-width backgrounds inside the panel.
        }
        // Remove paint on full-width internal boxes as well as the outer Zorin panel.
        const strip=(a,depth)=>{
            if (depth>6) return;
            for (const b of a.get_children()) {
                if (b===this.base || !b.visible || b.width<r.w*.94 || b.height<r.h*.66 || b.height>r.h+22) continue;
                if (!(b instanceof St.Button)) this.clear(b);
                strip(b,depth+1);
            }
        };
        strip(panel,0);
        for (let a=panel;a && a!==Main.uiGroup;a=a.get_parent()) {
            if (a===panel || a.height<=r.h+32) {
                this.clear(a);
                // Zorin can paint a separate, full-width non-interactive backing actor.
                for (const b of a.get_children()) {
                    if (b===this.base || b===panel || b.reactive || !b.visible || b.width<r.w*.95 ||
                            b.height<r.h*.70 || b.height>r.h+12) continue;
                    const id=(b.name??'')+' '+(b.get_style_class_name?.()??'');
                    if (b.get_children().length===0 || /panel[-_ ]?(background|bg)|background[-_ ]?panel|taskbar[-_ ]?(background|bg)/i.test(id)) this.clear(b);
                }
            }
        }
    }
}
// Blur the pixels behind a surface. The actual content remains crisp.
// If the compositor has no suitable effect, keep the opaque theme.
function frost(node,radius) {
    if (!Shell.BlurEffect || !Shell.BlurMode) return null;
    const effect=new Shell.BlurEffect({mode:Shell.BlurMode.BACKGROUND,brightness:0.81});
    if ('radius' in effect) effect.radius=radius;
    else if ('sigma' in effect) effect.sigma=radius/2;
    else return null;
    node.add_effect_with_name('hexane-lunar-backdrop',effect);
    return effect;
}

export class Glass {
    constructor(h) {
        this.h=h;
        this.enabled=h.settings.get_boolean('blur');
        this.blocked=!!Main.overview.visible;
        this.menus=[];
        this.terminal=null;
        this.moving=false;
        const refresh=()=>{
            for(const fn of this.menus) h.part('menu blur',fn);
            h.part('terminal blur',()=>this.focus());
        };
        h.part('battery mode',()=>{
            if(!Gio.DBusProxy)return;
            Gio.DBusProxy.new_for_bus(Gio.BusType.SYSTEM,Gio.DBusProxyFlags.NONE,null,
                'org.freedesktop.UPower','/org/freedesktop/UPower','org.freedesktop.UPower',
                h.cancel,(_src,result)=>{
                    if(h.cancel.is_cancelled())return;
                    h.part('power provider',()=>{
                        const p=Gio.DBusProxy.new_for_bus_finish(result);
                        const sync=()=>{
                            const battery=h.options?.ecoMode!==false && p.get_cached_property('OnBattery')?.unpack()===true;
                            if(h.eco===battery)return;
                            h.eco=battery;
                            refresh();
                            h.onEco?.();
                        };
                        h.hook(p,'g-properties-changed',sync);
                        sync();
                    });
                });
        });
        const banner=Main.messageTray?._bannerBin;
        if (banner?.add_style_class_name) {
            banner.add_style_class_name('hx-banners');
            h.clean(()=>banner.remove_style_class_name('hx-banners'));
        }
        for (const area of ['quickSettings','dateMenu']) {
            const menu=Main.panel.statusArea[area]?.menu;
            if (menu?.actor) h.part(area,()=>this.menu(menu));
        }
        h.clean(()=>this.detach());
        h.hook(Main.overview,'showing',()=>{this.blocked=true;refresh();});
        h.hook(Main.overview,'hidden',()=>{this.blocked=false;refresh();});
        h.hook(Main.sessionMode?.connect?Main.sessionMode:null,'updated',refresh);
        h.hook(h.settings?.connect?h.settings:null,'changed::blur',()=>{
            this.enabled=h.settings.get_boolean('blur');
            refresh();
        });
        h.hook(global.display,'notify::focus-window',()=>this.focus());
        h.hook(global.workspace_manager,'active-workspace-changed',()=>this.focus());
        h.hook(global.display,'in-fullscreen-changed',()=>this.focus());
        h.hook(global.display,'grab-op-begin',()=>{this.moving=true;this.detach();});
        h.hook(global.display,'grab-op-end',()=>{this.moving=false;this.focus();});
        h.hook(global.window_manager,'map',(_wm,a)=>{
            if (global.display.focus_window===a?.meta_window) this.focus();
        });
        h.hook(global.window_manager,'destroy',(_wm,a)=>{
            if (a===this.terminal?.actor) this.detach();
        });
        this.focus();
    }
    allowed() {
        return this.enabled && !this.h.eco && !this.blocked && !Main.sessionMode.isLocked;
    }
    menu(menu) {
        const actor=menu.actor;
        actor.add_style_class_name('hx-menu');
        let effect=null;
        let open=!!menu.isOpen;
        const clear=()=>{
            if (!effect) return;
            const previous=effect;
            effect=null;
            safely(()=>actor.remove_effect(previous));
            safely(()=>actor.remove_style_class_name('hx-glass'));
        };
        const sync=()=>{
            if (!this.allowed() || !open || !actor.mapped) {clear();return;}
            if (!effect) {
                effect=frost(actor,24);
                if (effect) actor.add_style_class_name('hx-glass');
            }
        };
        this.h.clean(()=>{clear();actor.remove_style_class_name('hx-menu');});
        this.menus.push(sync);
        this.h.hook(menu,'open-state-changed',(_m,on)=>{open=!!on;sync();});
        this.h.hook(actor,'notify::mapped',sync);
        sync();
    }
    detach() {
        const t=this.terminal;
        if (!t) return;
        this.terminal=null;
        for (const [obj,id] of t.signals) safely(()=>obj.disconnect(id));
        safely(()=>t.layer.destroy());
    }
    focus() {
        const w=global.display.focus_window;
        if (this.terminal && this.terminal.w!==w) this.detach();
        if (!this.allowed() || this.moving || !w || w.get_window_type()!==Meta.WindowType.NORMAL ||
            !/^(gnome-terminal(-server)?|org\.gnome\.terminal)$/i.test(w.get_wm_class()??'') ||
            w.is_fullscreen() || w.minimized || !w.showing_on_its_workspace()) {
            this.detach();
            return;
        }
        const actor=w.get_compositor_private();
        if (!actor || !actor.get_parent()) {this.detach();return;}
        if (this.terminal?.actor===actor) {this.position();return;}
        this.detach();
        const layer=new St.Widget({style_class:'hx-terminal-frost',visible:false,reactive:false});
        const t=this.terminal={actor,w,layer,signals:[]};
        const on=(obj,name,fn)=>t.signals.push([obj,obj.connect(name,()=>{
            if (this.terminal===t) this.h.part('terminal '+name,fn);
        })]);
        try {
            if (!frost(layer,14)) {this.detach();return;}
            actor.get_parent().insert_child_below(layer,actor);
            const move=()=>this.position();
            on(actor,'destroy',()=>this.detach());
            on(actor,'notify::mapped',move);
            on(actor,'notify::opacity',move);
            on(w,'position-changed',move);
            on(w,'size-changed',move);
            on(w,'notify::minimized',move);
            on(global.display,'restacked',move);
            this.position();
        } catch (e) {
            this.detach();
            throw e;
        }
    }
    position() {
        const t=this.terminal;
        if (!t || t.busy) return;
        t.busy=true;
        try {
            const {actor,w,layer}=t;
            const parent=actor.get_parent();
            if (!parent || layer.get_parent()!==parent || w!==global.display.focus_window) {
                this.detach();
                return;
            }
            if (!actor.mapped || !actor.visible || actor.opacity<250 || w.minimized ||
                w.is_fullscreen() || !w.showing_on_its_workspace() || !this.allowed()) {
                layer.hide();
                return;
            }
            const r=w.get_frame_rect();
            if (r.width<30 || r.height<30) {layer.hide();return;}
            if (layer.get_next_sibling()!==actor) parent.set_child_below_sibling(layer,actor);
            frame(layer,r.x+5,r.y+5,r.width-10,r.height-10);
            if (!layer.visible) layer.show();
        } finally {t.busy=false;}
    }
}
