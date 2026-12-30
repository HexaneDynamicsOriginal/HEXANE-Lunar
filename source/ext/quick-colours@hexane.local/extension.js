import Gio from 'gi://Gio';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import GLib from 'gi://GLib';

function rgb(hex){return [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16));}
function mix(a,b,t){
    return a.map((x,i)=>Math.round(x+(b[i]-x)*t));
}
function ink(a){
    const [r,g,b]=a.map(x=>x<=10?x/3294.6:((x/255+.055)/1.055)**2.4);
    return .2126*r+.7152*g+.0722*b>.179?'#000000':'#ffffff';
}
function palette([on,bg,accent,alpha],light=false){
    // Derive the daylight colours without changing the user's stored preset.
    if(light && bg.toUpperCase()==='#17181D' && accent.toUpperCase()==='#C4C7D0'){
        bg='#F3F5FA';
        accent='#44526A';
    }
    if(!on||![bg,accent].every(x=>/^#[0-9a-f]{6}$/i.test(x)))return null;
    const back=rgb(bg),active=rgb(accent),fg=ink(back);
    const towards=rgb(fg);
    const paint=(a,o=1,tile=false)=>{
        const fill='rgba('+a.join(',')+','+o+')';
        // Zorin can style a checked tile with a separate gradient layer.
        const stops=light&&tile?'background-gradient-start:'+fill+';background-gradient-end:'+fill+';':'';
        return 'background-image:none;background-color:'+fill+';'+stops+'color:'+ink(a)+';';
    };
    const surface=mix(back,towards,.105);
    return {
        panel:paint(back,Math.max(.65,Math.min(1,alpha/100)))+'border-color:rgba('+towards.join(',')+',0.19);',
        button:(checked,hover)=>paint(hover?mix(checked?active:surface,checked?rgb(ink(active)):towards,.09):checked?active:surface,1,true),
        slider:'-barlevel-active-background-color:'+accent+';-barlevel-background-color:rgb('+mix(back,towards,.22).join(',')+');color:'+fg+';',
        pulse:paint(mix(back,[0,0,0],light ? .07 : .18)),bar:'background-color:'+accent+';',
        reading:'color:'+fg+';',brand:'color:'+(light?fg:accent)+';',track:'background-color:rgb('+mix(back,towards,.22).join(',')+');'
    };
}
export default class QuickColours extends Extension {
    enable(){
        this.menu=Main.panel.statusArea.quickSettings.menu;
        this.prefs=this.getSettings();
        this.nodes=new Map();
        this.ui=new Gio.Settings({schema_id:'org.gnome.desktop.interface'});
        this.scheme=this.ui.connect('changed::color-scheme',()=>this.refresh());
        this.jobs=0;
        this.changed=this.prefs.connect('changed::palette',()=>this.refresh());
        this.open=this.menu.connect('open-state-changed',(_m,open)=>{
            if(open){this.refresh();this.later();}
        });
        this.grid=this.menu._grid;
        this.added=this.grid?.connect('child-added',()=>this.later());
        this.refresh();
    }
    later(){
        if(this.jobs)return;
        this.jobs=GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE,()=>{
            this.jobs=0;this.refresh();return GLib.SOURCE_REMOVE;
        });
    }
    paint(a,item){
        if(!this.colours||item.busy)return;
        const current=a.get_style();
        if(current!==item.last)item.orig=current;
        const c=this.colours;
        let css=c[item.key];
        if(item.key==='button'||item.key==='caption'){
            const source=item.source;
            css=c.button(source.checked,source.hover);
            if(item.key==='caption')css='background-color:transparent;'+css.slice(css.lastIndexOf('color:'));
        }
        const next=(item.orig?item.orig.trim().replace(/;*$/,';'):'')+css;
        item.last=next;
        if(current===next)return;
        item.busy=true;
        try {a.set_style(next);} finally {item.busy=false;}
    }
    watch(a,key,source){
        let item=this.nodes.get(a);
        if(!item){
            item={key,source,orig:a.get_style(),signals:[]};
            this.nodes.set(a,item);
            const update=()=>this.paint(a,item);
            item.signals.push(a.connect('destroy',()=>this.nodes.delete(a)));
            item.signals.push(a.connect('notify::style',update));
            if(key==='button'){
                const repaint=()=>{
                    for(const [child,entry] of this.nodes)if(entry.source===a)this.paint(child,entry);
                };
                item.signals.push(a.connect('notify::checked',repaint));
                item.signals.push(a.connect('notify::hover',repaint));
            }
        }
        this.paint(a,item);
    }
    release(a,item){
        for(const id of item.signals)a.disconnect(id);
        if(a.get_style()===item.last)a.set_style(item.orig);
        this.nodes.delete(a);
    }
    refresh(){
        const light=this.ui.get_string('color-scheme')!=='prefer-dark';
        this.colours=palette(this.prefs.get_value('palette').deep_unpack(),light);
        const found=new Set();
        const visit=(a,source=null)=>{
            const has=k=>a.has_style_class_name?.(k);
            let key;
            if(a===this.menu.box)key='panel';
            else if(has('quick-toggle')||has('quick-toggle-arrow')){key='button';source=a;}
            else if(source&&(has('quick-toggle-title')||has('quick-toggle-icon')||has('quick-toggle-subtitle')))key='caption';
            else if(has('slider'))key='slider';
            else if(has('hx-pulse'))key='pulse';
            else if(light&&(has('hx-unit')||has('hx-number')))key='reading';
            else if(has('hx-brand'))key='brand';
            else if(has('hx-track-fill'))key='bar';
            else if(has('hx-track-meter'))key='track';
            if(key&&a.set_style){found.add(a);this.watch(a,key,source);}
            for(const child of a.get_children())visit(child,source);
        };
        if(this.colours)visit(this.menu.box);
        for(const [a,item] of this.nodes)if(!found.has(a))this.release(a,item);
    }
    disable(){
        if(this.jobs)GLib.Source.remove(this.jobs);
        this.ui.disconnect(this.scheme);
        this.ui=null;
        this.prefs.disconnect(this.changed);
        this.menu.disconnect(this.open);
        if(this.added)this.grid.disconnect(this.added);
        for(const [a,item] of this.nodes)this.release(a,item);
        this.grid=this.menu=this.prefs=this.nodes=null;
    }
}
