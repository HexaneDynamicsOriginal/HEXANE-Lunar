import Gio from 'gi://Gio';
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
        this.ui=new Gio.Settings({schema_id:'org.gnome.desktop.interface'});
        this.targets=[Main.panel,...this.actors];
        const sync=()=>{
            for(const actor of this.targets){
                if(this.ui.get_string('color-scheme')==='prefer-dark')
                    actor.remove_style_class_name('hx-lunar-light-scheme');
                else actor.add_style_class_name('hx-lunar-light-scheme');
            }
        };
        this.scheme=this.ui.connect('changed::color-scheme',sync);
        sync();
    }
    disable(){
        this.ui.disconnect(this.scheme);
        this.ui=null;
        for(const actor of this.targets)actor.remove_style_class_name('hx-lunar-light-scheme');
        this.targets=[];
        for (const a of this.actors) a.remove_style_class_name('moon-grey');
        this.actors=[];
    }
}
