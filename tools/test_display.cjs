// Exercise the actual panel code with a small headless actor tree.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const src = fs.readFileSync(__dirname+'/../source/ext/lunar@hexane.local/glass.js','utf8');
const uiGroup = {insert_child_below(a,b){assert.equal(b,panel);a.parent=this;}};
const panel = {height:52,get_parent:()=>uiGroup,get_children:()=>children};
const Main = {uiGroup,panel};
const St = {Settings:{get:()=>({enable_animations:false})}};
const Panel = vm.runInNewContext(src.replace(/^import .+$/gm,'').replace(/^export /gm,'')+'\nPanel',{Main,St});
const children = [[0,120],[350,420],[1180,220]].map(([x,width])=>({
    x,width,height:52,visible:true,mapped:true,opacity:255,translation_y:0,translation_x:0,
    get_children:()=>[],connect:()=>1,disconnect(){}
}));
const base = {get_parent(){return this.parent},show(){},set_position(){},set_size(){}};
const p = Object.assign(Object.create(Panel.prototype),{base,direct:new Map(),styles:new Map(),
    h:{part(){}},note(){},morph:{opts:{},set(bins,w,h,merged){this.t=+merged;p.lift()}}});
const r={x:0,y:848,w:1400,h:52};
for(let i=0;i<100;i++){
    const layout=p.directLayout(panel,r,r);
    assert.equal(layout.bins.length,3);
    p.drawDirect(panel,r,r,layout,i%2===1);
    assert.equal(p.direct.size,3);
    assert.equal(children[1].translation_x,140);
    for(const a of children)assert.equal(a.translation_y,i%2?0:-8);
    if(i%5===0){
        for(const a of children)p.unwatch(a);
        for(const a of children)assert.equal(a.translation_y+a.translation_x,0);
    }
}
console.log('100 simulated panel updates passed');
