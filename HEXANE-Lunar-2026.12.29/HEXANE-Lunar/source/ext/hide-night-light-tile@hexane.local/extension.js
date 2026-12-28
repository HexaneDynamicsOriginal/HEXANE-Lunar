import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

export default class HideNightLightTile extends Extension {
    enable() {
        this._target = null;
        this._menu = Main.panel.statusArea.quickSettings.menu;
        this._openId = this._menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this._findTile();
        });
        this._findTile();
    }

    _findTile() {
        if (this._target)
            return;
        const panel = Main.panel.statusArea.quickSettings;
        const group = panel._nightLight ?? panel._nightLightIndicator;
        const items = group?.quickSettingsItems ?? [];
        const specific = t => t?.constructor?.name === 'NightLightToggle' ||
            t?.constructor?.name === 'NightLightQuickToggle';
        // Match the built-in group first. Avoid label, color and grid position.
        let tile = items.find(specific) ?? (items.length === 1 ? items[0] : null);
        if (!tile)
            tile = panel.menu._grid?.get_children?.().find(specific);
        if (!tile || typeof tile.hide !== 'function')
            return;
        this._target = tile;
        this._hid = false;
        this._destroyId = tile.connect('destroy', () => {
            this._target = null;
        });
        const hideIfVisible = () => {
            if (tile.visible) {
                this._hid = true;
                tile.hide();
            }
        };
        this._visibilityId = tile.connect('notify::visible', hideIfVisible);
        hideIfVisible();
    }

    disable() {
        this._menu.disconnect(this._openId);
        this._menu = null;
        const tile = this._target;
        this._target = null;
        if (tile) {
            tile.disconnect(this._visibilityId);
            tile.disconnect(this._destroyId);
            if (this._hid)
                tile.show();
        }
    }
}
