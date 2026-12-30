import Meta from 'gi://Meta';
// HEXANE • two panel popups only. GNOME Shell 46.
import Clutter from 'gi://Clutter';
import GObject from 'gi://GObject';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

const smooth=x=>x<=0?0:x>=1?1:x*x*(3-2*x);
const Funnel=GObject.registerClass(class HexanePanelFunnel extends Clutter.DeformEffect {
    vfunc_modify_paint_volume(){return false;}
    vfunc_deform_vertex(w,h,v){
        const p=this.amount;
        if(!p)return;
        const u=v.tx, t=this.bottom?v.ty:1-v.ty;
        // The edge nearest the button draws in first. Each band stays ordered.
        const neck=smooth((p-.37*(1-t))/.63);
        const fall=smooth((p-.12)/.88);
        const pull=fall+(1-fall)*neck*.68;
        const end=this.x+(u-.5)*this.tip;
        v.x=w*(u+(end-u)*pull);
        const y=t+(this.y-t)*fall;
        v.y=h*(this.bottom?y:1-y);
    }
});

class PopupFlow {
    constructor(menu) {
        this.menu=menu;
        this.quick=menu===Main.panel.statusArea.quickSettings?.menu;
        this.cached=null;this.closing=false;
        const a=this.a=menu._boxPointer;
        this.startOpen=a.open;
        this.startClose=a.close;
        this.openFn=(animate,done)=>this.play(true,animate,done);
        this.closeFn=(animate,done)=>this.play(false,animate,done);
        this.key=a.connect('destroy',()=>{this.cancel();this.a=null;});
        a.open=this.openFn;
        a.close=this.closeFn;
    }
    cancel(){
        const t=this.timer;this.timer=null;
        if(t)t.stop();
        if(this.effect){
            this.a.remove_effect(this.effect);
            this.effect=null;
            this.a.opacity=255;
        }
        this.finish=null;this.closing=false;
    }
    target(){
        const s=this.menu.sourceActor,a=this.a;
        if(!s?.mapped||!a.mapped||a.has_allocation?.()===false)return false;
        const [x,y]=a.get_transformed_position(),[w,h]=a.get_transformed_size();
        const [left,top]=s.get_transformed_position(),[sw,sh]=s.get_transformed_size();
        if(!(sw>0&&sh>0&&w>5&&h>5))return false;
        const X=(left+sw/2-x)/w,Y=(top+sh/2-y)/h;
        if(!Number.isFinite(X+Y)||X<-.6||X>1.6||(Y>.24&&Y<.76))return false;
        const f=this.effect;
        f.bottom=Y>.5;f.y=Math.max(1,f.bottom?Y:1-Y);
        f.x=X;f.tip=Math.min(30,sw*.48)/w;
        if(this.quick)this.cached={bottom:f.bottom,y:f.y,x:f.x,tip:f.tip};
        return true;
    }
    play(open,animate,done){
        const a=this.a;
        const native=open?this.startOpen:this.startClose;
        if(!open&&!a.visible)return;
        const folding=this.quick&&!open&&!Main.sessionMode.isLocked&&!Main.sessionMode.isGreeter&&!Main.overview?.visible;
        if(folding&&this.closing)return;
        if(folding)animate=-1;
        const initial=this.effect?.amount??(open?1:0);
        this.cancel();
        if(prefs()[this.menu===Main.panel.statusArea.dateMenu?.menu?"flowDate":"flowQuick"]===false||!animate||Main.sessionMode.isLocked||!St.Settings.get().enable_animations||
            (!this.menu.sourceActor?.mapped&&!(folding&&this.cached))||(!open&&!a.mapped))
            return native.call(a,animate,done);
        let opened=false;
        const finish=()=>{
            if(!this.a)return;
            this.cancel();
            if(!open)this.startClose.call(a,0,done);
        };
        try{
            if(open){this.startOpen.call(a,0,done);opened=true;}
            else {this.closing=true;a._muteInput=true;a._muteKeys=true;}
            const f=this.effect=new Funnel();
            f.amount=initial;f.bottom=true;f.x=.8;f.tip=.05;f.y=1.06;
            f.set_n_tiles(4,32);
            a.add_effect(f);
            const paint=p=>{
                f.amount=p;
                a.opacity=Math.round(255*(1-smooth((p-.79)/.21)));
                f.invalidate();
            };
            if(folding){
                // PULSE can invalidate layout during close. Freeze target before
                // the grid reflows, without measuring the distorted geometry.
                if(!this.target()&&this.cached)Object.assign(f,this.cached);
                paint(initial);
            }else if(this.target())paint(initial);
            else if(open)a.opacity=0;
            else return finish();
            const dist=open?initial:1-initial;
            if(dist<.015)return finish();
            const timer=this.timer=new Clutter.Timeline({actor:a,duration:Math.max(65,Math.round((prefs().flowTime??305)*(open?1:.885)*dist))});
            this.finish=finish;
            timer.connect('new-frame',()=>{
                if(this.timer!==timer)return;
                try{
                    if(Main.sessionMode.isLocked||!a.mapped)return finish();
                    if(!folding&&!this.target()){if(open&&timer.get_progress()<.22)return;return finish();}
                    const t=timer.get_progress();
                    paint(initial+(open?-dist:dist)*t);
                }catch(e){console.warn('Lunar Flow: '+e);finish();}
            });
            timer.connect('completed',()=>{if(this.timer===timer)finish();});
            timer.start();
        }catch(e){
            console.warn('Lunar Flow: '+e);
            this.cancel();
            if(!opened)native.call(a,0,done);
        }
    }
    destroy(){
        const a=this.a;
        if(!a)return;
        if(this.finish)this.finish();
        if(!this.a)return;
        a.disconnect(this.key);
        if(a.open===this.openFn)a.open=this.startOpen;
        if(a.close===this.closeFn)a.close=this.startClose;
        this.a=null;
    }
}

function prefs(){
    return Main.extensionManager?.lookup('lunar@hexane.local')?.stateObj?._session?.options??{};
}
function polish(owner){
    owner.off=[];
    function listen(obj,signal,fn,after=false){
        if(!obj?.connect)return;
        const id=after?obj.connect_after(signal,fn):obj.connect(signal,fn);
        owner.off.push(()=>obj.disconnect(id));
    }
    const banner=Main.messageTray?._bannerBin;
    if(banner?.add_style_class_name){
        banner.add_style_class_name('lf-banners');
        owner.off.push(()=>banner.remove_style_class_name('lf-banners'));
    }
    for(const item of owner.items){
        const a=item.a;
        let prev=null,side='';
        function clear(){
            if(prev){try{prev.remove_style_class_name(side);}catch{}}
            prev=null;side='';
        }
        owner.off.push(clear);
        listen(a,'motion-event',(box,event)=>{
            let node=global.stage.get_event_actor?.(event)??event.get_source?.();
            if (!node || !box.contains(node)) {clear();return Clutter.EVENT_PROPAGATE;}
            while(node&&node!==box&&!(node instanceof St.Button))node=node.get_parent();
            if(!node||node===box||prefs().highlights===false){clear();return Clutter.EVENT_PROPAGATE;}
            const [x]=event.get_coords(),[left]=node.get_transformed_position(),[w]=node.get_transformed_size();
            const fraction=(x-left)/Math.max(w,1);
            const name=fraction<.35?'lf-left':fraction>.65?'lf-right':'lf-mid';
            if(node!==prev||side!==name){
                clear();prev=node;side=name;node.add_style_class_name(name);
            }
            return Clutter.EVENT_PROPAGATE;
        });
        listen(a,'leave-event',()=>{clear();return Clutter.EVENT_PROPAGATE;});
        listen(a,'hide',clear);
    }
    if(!global.window_manager?.connect_after)return;
    for(const signal of ['map','destroy','size-changed']){
        try{
            listen(global.window_manager,signal,(_wm,a)=>{
                // Motion owns map and resize when enabled. Never retune its curves.
                if(signal!=='destroy'&&Main.extensionManager?.lookup('lunar-motion@hexane.local')?.stateObj?.token)return;
                if(!a?.meta_window||Main.sessionMode.isLocked||!St.Settings.get().enable_animations||
                    a.meta_window.get_window_type()!==Meta.WindowType.NORMAL||prefs().spring===false)return;
                for(const prop of ['scale-x','scale-y']){
                    const t=a.get_transition(prop);
                    if(!t||t.get_duration()<60||t.get_duration()>600)continue;
                    const modes=Clutter.AnimationMode;
                    t.set_progress_mode(signal==='destroy'?modes.EASE_IN_CUBIC:
                        signal==='map'?modes.EASE_OUT_BACK:modes.EASE_OUT_QUINT);
                }
            },true);
        }catch(e){console.warn('Lunar Flow: '+e);}
    }
}

export default class LunarFlow extends Extension {
    enable(){
        this.items=[];
        try{
            for(const key of ['quickSettings','dateMenu']){
                const menu=Main.panel.statusArea[key]?.menu;
                if(menu?._boxPointer?.open&&menu._boxPointer.close)
                    this.items.push(new PopupFlow(menu));
            }
            polish(this);
        }catch(e){this.disable();throw e;}
    }
    disable(){
        for(const fn of (this.off??[]).reverse()){try{fn();}catch{}}this.off=[];
        for(const item of this.items??[])item.destroy();
        this.items=[];
    }
}
