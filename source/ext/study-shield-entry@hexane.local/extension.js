import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as QS from 'resource:///org/gnome/shell/ui/quickSettings.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

// The installer substitutes an exact, locally registered desktop ID or null.
// The shell owns window activation. No command lines are assembled here.
const DESKTOP_ID = null ?? 'study-shield.desktop';
const ICON = 'security-high-symbolic';
let timerEnd = 0;

function bringUpStudyShield() {
    const apps = Shell.AppSystem.get_default();
    const known = DESKTOP_ID ? apps.lookup_app(DESKTOP_ID) : null;
    if (known) {
        const first = known.get_windows().find(w => !w.skip_taskbar);
        if (first)
            Main.activateWindow(first);
        else
            known.activate();
        return;
    }
    // Some locally built apps run under a generic Python app ID.
    // Only bring a uniquely named, already open Study Shield window forward.
    const matches = [];
    for (const app of apps.get_running()) {
        for (const win of app.get_windows()) {
            if (!win.skip_taskbar && win.get_title() === 'Study Shield')
                matches.push(win);
        }
    }
    if (matches.length === 1)
        Main.activateWindow(matches[0]);
    else
        Main.notify('Study Shield', matches.length > 1
            ? 'Choose your Study Shield window in the overview.'
            : 'No unique launcher found. Open Study Shield once from its usual shortcut.');
}

// No commands to change the lock. This is the same status message as the GTK UI.
const SOCKET_PATH = '/run/study-shield/shield.sock';

function publicStatus(line) {
    const result = JSON.parse(line);
    const s = result?.state;
    if (result?.ok !== true || typeof s?.active !== 'boolean' || typeof s.paired !== 'boolean')
        return null;
    if (!s.paired)
        return s.active ? null : {paired: false, active: false, start: null};
    const seconds = s.activated_at;
    const start = s.active && Number.isFinite(seconds) && seconds > 0 &&
        seconds <= Date.now() / 1000 + 5 ? seconds * 1000 : null;
    // Other fields are irrelevant to the desktop. Never log, cache, or render them.
    return {paired: true, active: s.active, start};
}

function readStatus(cancel, report) {
    let connection = null;
    let done = false;
    let timeout = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 2400, () => {
        timeout = 0;
        finish(null);
        return GLib.SOURCE_REMOVE;
    });
    function close(conn) {
        try {
            conn?.close_async(GLib.PRIORITY_DEFAULT, null, (stream, res) => {
                try { stream.close_finish(res); } catch {}
            });
        } catch {}
    }
    function finish(status) {
        if (done)
            return;
        done = true;
        if (timeout)
            GLib.Source.remove(timeout);
        cancel.cancel();
        close(connection);
        report(status);
    }
    const decoder = new TextDecoder('utf-8');
    let response = '';
    function takeChunk() {
        connection.get_input_stream().read_bytes_async(4096, GLib.PRIORITY_DEFAULT, cancel, (stream, res) => {
            try {
                const bytes = stream.read_bytes_finish(res);
                if (done)
                    return;
                if (bytes.get_size() === 0)
                    return finish(null);
                // The daemon's json.dumps uses ASCII escaping.
                response += decoder.decode(bytes.get_data());
                if (response.length > 16384)
                    return finish(null);
                const newline = response.indexOf('\n');
                if (newline < 0)
                    return takeChunk();
                const status = publicStatus(response.slice(0, newline));
                response = '';
                finish(status);
            } catch {
                finish(null);
            }
        });
    }
    try {
        const client = new Gio.SocketClient({family: Gio.SocketFamily.UNIX,
            enable_proxy: false, timeout: 2});
        client.connect_async(Gio.UnixSocketAddress.new(SOCKET_PATH), cancel, (source, result) => {
            try {
                const conn = source.connect_finish(result);
                if (done)
                    return close(conn);
                connection = conn;
                if (conn.get_socket().get_credentials().get_unix_user() !== 0)
                    return finish(null);
                const msg = new GLib.Bytes(new TextEncoder().encode('{"type":"GET_STATE"}\n'));
                conn.get_output_stream().write_bytes_async(msg, GLib.PRIORITY_DEFAULT,
                    cancel, (out, res) => {
                        try {
                            const sent = out.write_bytes_finish(res);
                            if (done)
                                return;
                            if (sent !== msg.get_size())
                                return finish(null);
                            takeChunk();
                        } catch {
                            finish(null);
                        }
                    });
            } catch {
                finish(null);
            }
        });
    } catch {
        finish(null);
    }
    return () => finish(null);
}

function elapsed(start) {
    if (start === null)
        return '';
    const mins = Math.max(0, Math.floor((Date.now() - start) / 60000));
    if (mins === 0)
        return 'Just started';
    return mins < 60 ? mins + ' min' : Math.floor(mins / 60) + 'h ' + (mins % 60) + 'm';
}

const StudyTile = GObject.registerClass(
class HexaneStudyShieldTile extends QS.QuickMenuToggle {
    constructor(icon) {
        super({title: 'Study Shield', subtitle: 'Checking…', iconName: ICON, toggleMode: false});
        this._shieldIcon = icon;
        this._shieldIcon.visible = false;
        this._disposed = false;
        this._reading = false;
        this._pollId = 0;
        this._endRead = null;
        this._snapshot = null;
        this._ownsQuiet = false;
        this._rendering = false;
        this._finishedUntil = 0;
        this.menu.setHeader(ICON, 'Study Shield', 'Brave · YouTube only');
        this._manage = this.menu.addAction('Open Study Shield', () => this._openApp());
        this._quiet = new PopupMenu.PopupSwitchMenuItem('Silence banners this session', false);
        this.menu.addMenuItem(this._quiet);
        this._quiet.connect('toggled', (_row, on) => {
            if (!this._rendering) {
                this._setQuiet(on);
                this._renderStatus();
            }
        });
        this._notifications = new Gio.Settings({schema_id: 'org.gnome.desktop.notifications'});
        this._changeId = this._notifications.connect('changed::show-banners', () => {
            if (this._notifications.get_boolean('show-banners'))
                this._ownsQuiet = false;
            if (!this._disposed)
                this._renderStatus();
        });
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._timerInfo = new PopupMenu.PopupMenuItem('Study timer', {reactive: false, can_focus: false});
        this.menu.addMenuItem(this._timerInfo);
        this._short = this.menu.addAction('Start 25-minute timer', () => this._beginTimer(25));
        this._long = this.menu.addAction('Start 50-minute timer', () => this._beginTimer(50));
        this._stopTimerRow = this.menu.addAction('Cancel timer', () => {
            timerEnd = 0;
            this._finishedUntil = 0;
            this._renderStatus();
        });
        this._quick = Main.panel.statusArea.quickSettings.menu;
        this._openId = this._quick.connect('open-state-changed', (_menu, open) => {
            if (open)
                this._pollStatus();
        });
        this.connect('clicked', () => this._openApp());
        this.connect('destroy', () => this._shutdown());
        this._renderStatus();
        this._pollStatus();
    }

    _pollStatus() {
        if (this._disposed || this._reading)
            return;
        if (this._pollId)
            GLib.Source.remove(this._pollId);
        this._pollId = 0;
        this._reading = true;
        this._endRead = readStatus(new Gio.Cancellable(), status => {
            this._reading = false;
            if (this._disposed)
                return;
            if (this._ownsQuiet && (!status?.active || status.start !== this._snapshot?.start))
                this._setQuiet(false);
            if (status?.active !== this._snapshot?.active)
                this._finishedUntil = 0;
            this._snapshot = status;
            this._renderStatus();
            const wait = this._quick.isOpen ? 3000 : status?.active ? 5000 : 12000;
            const delay = timerEnd ? Math.max(100, Math.min(wait, timerEnd - Date.now())) : wait;
            this._pollId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, delay, () => {
                this._pollId = 0;
                this._pollStatus();
                return GLib.SOURCE_REMOVE;
            });
        });
    }

    _renderStatus() {
        const s = this._snapshot;
        const active = s?.active === true;
        const desc = !s ? 'Status unavailable' : !s.paired ? 'Set up in app' :
            active ? 'Active' : 'Off';
        const pieces = [desc];
        if (active && s.start !== null)
            pieces.push(elapsed(s.start));
        if (timerEnd && timerEnd <= Date.now()) {
            timerEnd = 0;
            this._finishedUntil = Date.now() + 60000;
            Main.notify('Study Shield', 'Timer finished. Your lock settings are unchanged.');
        }
        const running = timerEnd > 0;
        if (running)
            pieces.push(Math.ceil((timerEnd - Date.now()) / 60000) + ' min left');
        else if (s?.paired && this._finishedUntil > Date.now())
            pieces.push('Timer complete');
        this.checked = active;
        this._shieldIcon.visible = active;
        this.subtitle = pieces.join(' · ');
        this._manage.label.text = active ? 'Open Study Shield to unlock' : 'Open Study Shield';
        this._rendering = true;
        try {
            const existingQuiet = !this._notifications.get_boolean('show-banners') && !this._ownsQuiet;
            this._quiet.visible = active;
            this._quiet.label.text = existingQuiet ? 'Banners already off' : 'Silence banners this session';
            this._quiet.setSensitive(active && !existingQuiet && this._notifications.is_writable('show-banners'));
            this._quiet.setToggleState(existingQuiet || this._ownsQuiet);
        } finally {
            this._rendering = false;
        }
        this._timerInfo.label.text = running ? 'Timer only · no automatic unlock' : 'Study timer · independent of lock';
        this._short.visible = !running;
        this._long.visible = !running;
        this._stopTimerRow.visible = running;
    }

    _setQuiet(on) {
        // Opt in for this session only. Never override pre-existing quiet mode.
        if (on && !this._ownsQuiet && this._snapshot?.active &&
                this._notifications.get_boolean('show-banners')) {
            this._ownsQuiet = true;
            if (!this._notifications.set_boolean('show-banners', false))
                this._ownsQuiet = false;
        } else if (!on && this._ownsQuiet) {
            this._ownsQuiet = false;
            if (!this._notifications.get_boolean('show-banners'))
                this._notifications.set_boolean('show-banners', true);
        }
    }

    _beginTimer(minutes) {
        if (timerEnd > Date.now())
            return;
        this._finishedUntil = 0;
        timerEnd = Date.now() + minutes * 60000;
        this._renderStatus();
    }

    _openApp() {
        this._quick.close();
        try {
            bringUpStudyShield();
        } catch {
            Main.notify('Study Shield', 'Could not open the app. Use its usual shortcut.');
        }
    }

    _shutdown() {
        this._disposed = true;
        this._quick.disconnect(this._openId);
        this._notifications.disconnect(this._changeId);
        this._setQuiet(false);
        this._endRead?.();
        if (this._pollId)
            GLib.Source.remove(this._pollId);
        this._pollId = 0;
    }
});

export default class StudyShieldEntry extends Extension {
    enable() {
        this._indicator = new QS.SystemIndicator();
        const icon = this._indicator._addIndicator();
        icon.icon_name = ICON;
        icon.visible = false;
        this._indicator.quickSettingsItems.push(new StudyTile(icon));
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator, 2);
    }

    disable() {
        this._indicator.quickSettingsItems.forEach(item => item.destroy());
        this._indicator.destroy();
        this._indicator = null;
    }
}
