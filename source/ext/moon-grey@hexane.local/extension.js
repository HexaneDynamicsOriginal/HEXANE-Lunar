import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
export default class MoonGrey extends Extension {
    enable() {
        this.actors=[];
        for(const key of ['quickSettings','dateMenu']){
            const actor=Main.panel.statusArea[key]?.menu?.actor;
            if(!actor?.add_style_class_name)continue;
            actor.add_style_class_name('moon-grey');
            this.actors.push(actor);
        }
    }
    disable(){
        for (const a of this.actors) a.remove_style_class_name('moon-grey');
        this.actors=[];
    }
}
