import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class LunarOrder extends Extension {
    enable(){
        this.menu=Main.panel.statusArea.quickSettings.menu;
        const sort=()=>{
            const grid=this.menu._grid;
            if(!grid)return;
            const items=grid.get_children();
            const pulse=items.find(a=>a.has_style_class_name?.('hx-pulse'));
            if(!pulse)return;
            const syn=items.find(a=>a.title==='Synapse');
            const shield=items.find(a=>a.title==='Study Shield');
            const plane=items.find(a=>a.title==='Airplane Mode'||a.iconName==='airplane-mode-symbolic');
            if(plane&&syn&&items.indexOf(syn)!==items.indexOf(plane)+1)
                grid.set_child_above_sibling(syn,plane);
            if(shield&&grid.get_last_child()!==shield&&
               !(grid.get_last_child()===pulse&&pulse.get_previous_sibling()===shield))
                grid.set_child_above_sibling(shield,null);
            if(grid.get_last_child()!==pulse)grid.set_child_above_sibling(pulse,null);
        };
        this.id=this.menu.connect('open-state-changed',(_m,open)=>{if(open)sort();});
        sort();
    }
    disable(){
        this.menu.disconnect(this.id);
        this.menu=null;
    }
}
