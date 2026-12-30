// Exercise the actual panel code with a small headless actor tree.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const src = fs.readFileSync(__dirname+'/../source/ext/lunar@hexane.local/glass.js','utf8');
const uiGroup = {insert_child_below(a,b){assert.equal(b,panel);a.parent=this;}};
const panel = {height:52,get_parent:()=>uiGroup,get_children:()=>children};
const Main = {uiGroup,panel};
class Widget {
    set_position(x,y){Object.assign(this,{x,y})}
    set_size(width,height){Object.assign(this,{width,height})}
    get_style(){return this.style}
    set_style(style){this.style=style}
    show(){}
    hide(){}
}
const St = {Widget,Settings:{get:()=>({enable_animations:false})}};
const {Panel,Morph} = vm.runInNewContext(src.replace(/^import .+$/gm,'').replace(/^export /gm,'')+'\n({Panel,Morph})',{Main,St});
const children = [[0,120],[350,420],[1180,220]].map(([x,width])=>({
    x,width,height:52,visible:true,mapped:true,opacity:255,translation_y:0,translation_x:0,
    get_children:()=>[],connect:()=>1,disconnect(){}
}));
const base = Object.assign(new Widget(),{get_parent(){return this.parent},add_child(){}});
const p = Object.assign(Object.create(Panel.prototype),{base,backings:new Map(),direct:new Map(),styles:new Map(),
    h:{part(){}},note(){},morph:new Morph(base)});
p.morph.onLayout=()=>p.lift();
const r={x:0,y:848,w:1400,h:52};
for(let i=0;i<100;i++){
    const layout=p.directLayout(panel,r,r);
    assert.equal(layout.bins.length,3);
    p.drawDirect(panel,{x:0,y:0,width:1400,height:900},r,layout,i%2===1);
    assert.equal(p.direct.size,3);
    assert.equal(children[1].translation_x,140);
    for(const a of children)assert.equal(a.translation_y,i%2?0:-3);
    if(i%5===0){
        for(const a of children)p.unwatch(a);
        for(const a of children)assert.equal(a.translation_y+a.translation_x,0);
    }
}
console.log('100 simulated panel updates passed');

// 1280x800 VM, native 4px margins. Include a second monitor offset.
for (const x of [0,-1280]){
    const monitor={x,y:0,width:1280,height:800};
    const panelRect={x:x+4,y:748,w:1272,h:48};
    children[2].x=1052;
    const layout=p.directLayout(panel,panelRect,monitor);
    p.drawDirect(panel,monitor,panelRect,layout,false);
    assert.equal(base.y+base.height,795);
    assert.equal(base.height,44);
    for(let i=0;i<=100;i++){
        p.morph.t=i/100;
        p.morph.paint();
        assert.equal(base.x,x);
        assert.equal(base.width,1280);
        assert.ok(Math.abs(772+children[0].translation_y-base.y-base.height/2)<=0.5);
    }
    p.drawDirect(panel,monitor,panelRect,layout,true);
    assert.equal(base.y+base.height,800);
    assert.equal(p.morph.blocks[0].width,1280);
    assert.equal(p.morph.blocks[0].height,52);
}
console.log('Inset, animated centering and monitor edge checks passed');

const quick=fs.readFileSync(__dirname+'/../source/ext/quick-colours@hexane.local/extension.js','utf8');
const palette=vm.runInNewContext(quick.slice(quick.indexOf('function rgb'),quick.indexOf('export default'))+'\npalette');
const defaults=[true,'#17181D','#C4C7D0',94];
const custom=[true,'#211D2A','#D4BEFF',93];
assert.match(palette(defaults,true).panel,/243,245,250/);
assert.match(palette(defaults,false).panel,/23,24,29/);
assert.equal(palette(custom,true).panel,palette(custom,false).panel);
assert.equal(palette([false,...defaults.slice(1)],true),null);
for (const light of [true,false,true,false]){
    p.morph.light=light;
    for (const t of [0,.5,1]){
        p.morph.t=t;
        p.morph.paint();
        assert.ok(p.morph.blocks[0].style.includes(light?'243,245,250':'14,16,22'));
    }
}
console.log('Day/night panel, default and custom palette checks passed');
const active=palette(defaults,true).button(true,false);
assert.match(active,/background-gradient-start:rgba\(68,82,106,1\)/);
assert.match(active,/background-gradient-end:rgba\(68,82,106,1\)/);
assert.doesNotMatch(palette(defaults,false).button(true,false),/gradient/);
const background=new Widget();
Object.assign(background,{width:1272,height:48,visible:true,reactive:false,opacity:213,name:'panel-background',get_children:()=>[]});
const fake={get_parent:()=>uiGroup,get_children:()=>[background],height:48};
St.Button=class {};
p.morph.light=true;
p.clearPanel(fake,{w:1272,h:48});
assert.equal(background.opacity,0);
background.style+='background-color:white;';
p.clearPanel(fake,{w:1272,h:48});
assert.doesNotMatch(background.style,/white/);
p.morph.light=false;
p.clearPanel(fake,{w:1272,h:48});
assert.equal(background.opacity,213);
console.log('Tile stops and backing reset passed');

// Exercise real transition callbacks with a controllable stage clock.
const stage={};
class Timeline {
    constructor(opts){assert.equal(opts.actor,stage);this.d=opts.duration;this.cb={};}
    connect(k,fn){this.cb[k]=fn;}
    start(){this.running=true;}
    stop(){this.running=false;}
    get_progress(){return this.progress;}
    frame(u){this.progress=u;this.cb['new-frame']();if(u===1)this.cb.completed();}
}
let now=0,tick;
const clock={get_monotonic_time:()=>now,timeout_add:(_p,_d,fn)=>{tick=fn;return 12;},
    Source:{remove:()=>{tick=null;}},SOURCE_CONTINUE:true,SOURCE_REMOVE:false};
const shell={global:{stage},St,Main,GLib:clock,Clutter:{Timeline},console:{warn(){}},
    Meta:{WindowType:{NORMAL:1},MaximizeFlags:{BOTH:3}}};
const runtime=vm.runInNewContext(src.replace(/^import .+$/gm,'').replace(/^export /gm,'')+
    '\n({Morph,maximizedOnDesktop})',shell);
const win={located_on_workspace:()=>true,showing_on_its_workspace:()=>true,
    get_window_type:()=>1,get_monitor:()=>0,get_maximized:()=>win.flags};
for(const flags of [0,1,2,3]){
    win.flags=flags;
    assert.equal(runtime.maximizedOnDesktop(win,{}, {index:0}),flags===3);
}
const groups=[{x:5,w:100},{x:300,w:500},{x:1000,w:250}];
for(const light of [false,true]){
    const morph=new runtime.Morph(base);
    Object.assign(morph,{light,animations:true});
    const set=m=>morph.set(groups,1280,52,m);
    set(false);set(true);
    const first=morph.line;
    assert.equal(first.d,320);
    first.frame(.5);
    const width=morph.blocks[0].width;
    assert.ok(width>100&&width<203);
    set(true);assert.equal(morph.line,first);
    set(false);assert.equal(first.running,false);
    first.frame(1);assert.equal(morph.t,.5);
    morph.line.frame(1);assert.equal(morph.t,0);
    set(true);morph.line.frame(1);
    assert.equal(morph.blocks[0].width,1280);
    set(false);morph.line.frame(.5);assert.equal(morph.t,.5);
    morph.line.frame(1);assert.equal(morph.blocks[0].width,100);
    shell.Clutter.Timeline=null;
    set(true);now+=160000;assert.equal(tick(),true);assert.equal(morph.t,.5);
    now+=160000;assert.equal(tick(),false);assert.equal(morph.t,1);
    shell.Clutter.Timeline=Timeline;
    morph.animations=false;set(false);assert.equal(morph.line,null);assert.equal(morph.t,0);
}
console.log('Maximise, restore, interruption, timed fallback and reduced motion passed');
