import Gio from 'gi://Gio';
import St from 'gi://St';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as QuickSettings from 'resource:///org/gnome/shell/ui/quickSettings.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const BUS = 'com.hexane.Synapse1';
const PATH = '/com/hexane/Synapse1';
const ICON = 'phone-symbolic';

const PhoneTile = GObject.registerClass(
class HexanePhoneTile extends QuickSettings.QuickMenuToggle {
    constructor() {
        super({title: 'Synapse', iconName: ICON, toggleMode: false});
        this._cancel = new Gio.Cancellable();
        this._proxy = null;
        this._hooks = [];
        this._panelOwner = null;
        this._controlsOpen = false;
        this._updating = false;
        this.menu.setHeader(ICON, 'Synapse', 'Phone connection');
        this._navIcon = new St.Icon({iconName: 'emblem-system-symbolic', iconSize: 18});
        this._navButton = new St.Button({
            style_class: 'icon-button flat', child: this._navIcon,
            can_focus: true, accessible_name: 'Synapse controls',
        });
        this._navButton.connect('clicked', () => this._trayPage(!this._controlsOpen));
        this.menu.addHeaderSuffix(this._navButton);
        this._status = new PopupMenu.PopupMenuItem('Starting…', {reactive: false, can_focus: false});
        this.menu.addMenuItem(this._status);
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._send = this.menu.addAction('Send files…', () => this._activate('pick'));
        this._clip = this.menu.addAction('Send clipboard text…', () => this._activate('clipboard'));
        this._folder = this.menu.addAction('Received files', () => this._activate('received'));
        this._history = this.menu.addAction('Transfer history', () => this._activate('history'));
        this._line = new PopupMenu.PopupSeparatorMenuItem();
        this.menu.addMenuItem(this._line);
        this._check = this.menu.addAction('Connection details', () => this._activate('diagnostics'));
        this._show = this.menu.addAction('Open Synapse', () => this._activate('show'));
        this._login = new PopupMenu.PopupSwitchMenuItem('Start at login', false);
        this._media = new PopupMenu.PopupSwitchMenuItem('Allow phone media controls', false);
        this.menu.addMenuItem(this._login);
        this.menu.addMenuItem(this._media);
        this._login.connect('toggled', (_item, on) => this._traySwitch('login', on));
        this._media.connect('toggled', (_item, on) => this._traySwitch('media', on));
        this._windowAction = this.menu.addAction('Hide Synapse',
            () => this._activate(this._windowOpen ? 'hide' : 'show'));
        this._quitItem = this.menu.addAction('Quit Synapse…', () => this._activate('quit'));
        this.menu.connect('open-state-changed', (_menu, open) => {
            if (open)
                this._trayPage(false);
        });
        this.connect('clicked', () => this._activate('show'));
        this.connect('destroy', () => this._cleanup());
        this._refresh();
        Gio.DBusProxy.new_for_bus(Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_AUTO_START,
            null, BUS, PATH, BUS, this._cancel, (_src, result) => {
                try {
                    const proxy = Gio.DBusProxy.new_for_bus_finish(result);
                    if (this._cancel.is_cancelled())
                        return;
                    this._proxy = proxy;
                    this._hooks.push(proxy.connect('g-properties-changed', () => this._refresh()));
                    this._hooks.push(proxy.connect('notify::g-name-owner', () => this._refresh()));
                    this._refresh();
                } catch (e) {
                    if (!this._cancel.is_cancelled())
                        console.warn('Synapse Native: ' + e.message);
                }
            });
    }

    _trayPage(controls) {
        this._controlsOpen = controls;
        this._navIcon.icon_name = controls ? 'go-previous-symbolic' : 'emblem-system-symbolic';
        this._navButton.accessible_name = controls ? 'Back to Synapse' : 'Synapse controls';
        for (const row of [this._send, this._clip, this._folder, this._history, this._line, this._check, this._show])
            row.visible = !controls;
        for (const row of [this._login, this._media, this._windowAction, this._quitItem])
            row.visible = controls;
    }

    _traySwitch(name, on) {
        if (this._updating)
            return;
        this._activate(name + (on ? '-on' : '-off'), false);
        // Restore the confirmed values even if systemd rejected a change.
        if (this._traySyncId)
            GLib.Source.remove(this._traySyncId);
        this._traySyncId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1400, () => {
            this._traySyncId = 0;
            this._refresh();
            return GLib.SOURCE_REMOVE;
        });
    }

    _cleanup() {
        if (this._traySyncId)
            GLib.Source.remove(this._traySyncId);
        if (this._proxy?.g_name_owner && this._panelOwner) {
            this._proxy.call('Activate', new GLib.Variant('(s)', ['panel-off']),
                Gio.DBusCallFlags.NONE, 2000, null, null);
        }
        this._cancel.cancel();
        for (const id of this._hooks)
            this._proxy.disconnect(id);
        this._hooks = [];
        this._proxy = null;
    }

    _refresh() {
        const up = Boolean(this._proxy?.g_name_owner);
        const value = key => up ? this._proxy.get_cached_property(key)?.deepUnpack() : null;
        const online = value('Connected') === true;
        const battery = value('Battery');
        const level = Number.isInteger(battery) && battery >= 0 && battery <= 100
            ? battery + '%' : '';
        const charging = value('Charging') ? 'Charging' : '';
        const activity = value('Activity') || '';
        const details = [level, charging].filter(Boolean).join(' · ');
        const waiting = !up ? 'Start Synapse' : value('Listening') ? 'Waiting for phone' : 'No listener';
        this.checked = online;
        this.subtitle = online ? activity || details || 'Connected' : waiting;
        this._status.label.text = online
            ? ['Connected', details, activity].filter(Boolean).join(' · ') : waiting;
        this._send.setSensitive(online);
        this._clip.setSensitive(online);
        this._folder.setSensitive(up);
        this._history.setSensitive(up);
        this._check.setSensitive(up);
        this._show.label.text = up ? 'Open Synapse' : 'Start Synapse';
        const active = value('PanelActive') === true;
        this._navButton.visible = active;
        this._trayPage(active && this._controlsOpen);
        this._windowOpen = value('WindowVisible') === true;
        this._windowAction.label.text = this._windowOpen ? 'Hide Synapse' : 'Open Synapse';
        this._updating = true;
        try {
            this._login.setToggleState(value('StartAtLogin') === true);
            this._media.setToggleState(value('MediaAllowed') === true);
        } finally {
            this._updating = false;
        }
        if (!up)
            this._panelOwner = null;
        else if (this._panelOwner !== this._proxy.g_name_owner) {
            this._panelOwner = this._proxy.g_name_owner;
            this._activate('panel-on', false);
        }
    }

    _activate(action, close = true) {
        if (close)
            Main.panel.statusArea.quickSettings.menu.close();
        if (!this._proxy?.g_name_owner) {
            if (action === 'show') {
                try {
                    Gio.Subprocess.new(['/usr/bin/python3', '-I', '-B',
                        GLib.build_filenamev([GLib.get_home_dir(), '.local', 'share',
                            'hexane-synapse-native', 'manager.py']), 'open'], Gio.SubprocessFlags.NONE);
                } catch (e) {
                    Main.notify('Synapse', 'Open Synapse from the application menu.');
                }
            }
            return;
        }
        this._proxy.call('Activate', new GLib.Variant('(s)', [action]),
            Gio.DBusCallFlags.NONE, 3000, this._cancel, (proxy, result) => {
                try {
                    proxy.call_finish(result);
                } catch (e) {
                    if (this._cancel.is_cancelled())
                        return;
                    if (action === 'panel-on') {
                        this._panelOwner = null;
                        console.warn('Synapse: keeping tray icon until controls are ready.');
                    } else {
                        Main.notify('Synapse', 'Check the connection in Synapse and try again.');
                    }
                }
            });
    }
});

export default class SynapseNative extends Extension {
    enable() {
        this._indicator = new QuickSettings.SystemIndicator();
        this._indicator.quickSettingsItems.push(new PhoneTile());
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);
    }

    disable() {
        this._indicator.quickSettingsItems.forEach(item => item.destroy());
        this._indicator.destroy();
        this._indicator = null;
    }
}
