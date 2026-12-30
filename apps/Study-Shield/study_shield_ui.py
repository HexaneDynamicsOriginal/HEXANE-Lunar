#!/usr/bin/env python3
"""
Study Shield GTK3 Desktop App (study-shield-ui)
Uses pure GdkPixbuf for QR rendering (no python3-gi-cairo dependency) and supports Python 3.8+.
Closing this window NEVER disables an active shield.
"""
from __future__ import annotations

import json
import socket
import sys
import traceback
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from study_shield_qr import generate_matrix

SOCKET_PATH = "/run/study-shield/shield.sock"

APP_CSS = b"""
window {
    background-color: #121318;
    color: #F0F2F5;
}
.card {
    background-color: #1B1E26;
    border: 1px solid rgba(196, 207, 229, 0.25);
    border-radius: 22px;
    padding: 24px;
}
.title-label {
    font-size: 20px;
    font-weight: 800;
    color: #ffffff;
}
.sub-label {
    font-size: 13px;
    color: #9CA3AF;
}
.pill-off {
    background-color: rgba(148, 163, 184, 0.16);
    border: 1px solid rgba(148, 163, 184, 0.35);
    border-radius: 10px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
    color: #cbd5e1;
}
.pill-on {
    background-color: rgba(34, 197, 94, 0.18);
    border: 1px solid rgba(34, 197, 94, 0.45);
    border-radius: 10px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
    color: #86efac;
}
.pill-setup {
    background-color: rgba(245, 158, 11, 0.18);
    border: 1px solid rgba(245, 158, 11, 0.45);
    border-radius: 10px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 700;
    color: #fcd34d;
}
.step-chip {
    background-color: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 12px;
    padding: 7px 10px;
    font-size: 12px;
    font-weight: 700;
    color: #9CA3AF;
}
.step-chip-active {
    background-color: rgba(196, 207, 229, 0.22);
    border: 1px solid rgba(196, 207, 229, 0.65);
    border-radius: 12px;
    padding: 7px 10px;
    font-size: 12px;
    font-weight: 700;
    color: #ffffff;
}
.step-chip-done {
    background-color: rgba(34, 197, 94, 0.18);
    border: 1px solid rgba(34, 197, 94, 0.50);
    border-radius: 12px;
    padding: 7px 10px;
    font-size: 12px;
    font-weight: 700;
    color: #86efac;
}
.otp-entry {
    background-color: #252832;
    color: #ffffff;
    border: 1px solid rgba(196, 207, 229, 0.42);
    border-radius: 14px;
    font-family: monospace;
    font-size: 24px;
    font-weight: 700;
    padding: 10px 14px;
}
.secret-label {
    background-color: #252832;
    border: 1px solid rgba(196, 207, 229, 0.22);
    border-radius: 10px;
    padding: 8px 12px;
    font-family: monospace;
    font-size: 12px;
    color: #dbeafe;
}
button.btn-primary {
    background-image: none;
    background-color: #C4CFE5;
    color: #ffffff;
    border: none;
    border-radius: 10px;
    padding: 12px 20px;
    font-size: 14px;
    font-weight: 700;
}
button.btn-primary:hover {
    background-color: #E1E8F6;
}
button.btn-danger {
    background-image: none;
    background-color: rgba(244, 63, 94, 0.22);
    color: #fda4af;
    border: 1px solid rgba(244, 63, 94, 0.45);
    border-radius: 10px;
    padding: 10px 18px;
    font-size: 13px;
    font-weight: 700;
}
button.btn-danger:hover {
    background-color: rgba(244, 63, 94, 0.34);
}
button.btn-secondary {
    background-image: none;
    background-color: rgba(255, 255, 255, 0.08);
    color: #F0F2F5;
    border: 1px solid rgba(196, 207, 229, 0.24);
    border-radius: 10px;
    padding: 8px 16px;
    font-size: 12px;
    font-weight: 600;
}
.feedback-err {
    color: #fda4af;
    font-size: 12px;
    font-weight: 600;
}
.feedback-ok {
    color: #86efac;
    font-size: 12px;
    font-weight: 600;
}
.info-box {
    background-color: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 14px;
    padding: 12px 14px;
    font-size: 12px;
    color: #9CA3AF;
}

button.btn-primary, button.btn-primary label {color:#121318;}
button.btn-secondary {background:#252832;}
headerbar.moon label.title, window headerbar.moon .title {font-size:14px;font-weight:700;letter-spacing:0;}
window.hx button.nav.chosen {background:#C4CFE5;border-color:transparent;}
window.hx button.nav.chosen label, window.hx button.nav.chosen image, button.nav.active image {color:#121318;}
window.hx .bottom {border:none; padding-top:5px;}
window.hx button.tile {padding:10px;}
headerbar.moon {background:#1B1E26;color:#F0F2F5;border-bottom:1px solid #343844;box-shadow:none;padding:5px 9px;min-height:32px;}
headerbar.moon button.titlebutton {background:#343844;color:#F0F2F5;border:none;border-radius:9px;min-width:30px;min-height:30px;padding:0;margin:0 2px;box-shadow:none;text-shadow:none;}
headerbar.moon button.titlebutton:hover {background:#505666;}
headerbar.moon button.titlebutton.close:hover {background:#94364A;}
headerbar.moon button.titlebutton:active {background:#424959;}
headerbar.moon button.titlebutton image {color:#F0F2F5;}
"""


def send_daemon(payload: dict) -> dict:
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(4.0)
            sock.connect(SOCKET_PATH)
            sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            raw = b""
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                raw += chunk
                if b"\n" in raw:
                    break
            return json.loads(raw.decode("utf-8").strip())
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Cannot reach study-shieldd daemon ({exc}). Run: sudo systemctl status study-shieldd",
        }


def build_qr_pixbuf(text: str, target_px: int = 216) -> GdkPixbuf.Pixbuf:
    matrix = generate_matrix(text)
    quiet = 4
    n = len(matrix)
    total = n + quiet * 2
    scale = max(2, target_px // total)
    side = total * scale

    dark_rgb = bytes((11, 20, 46))
    light_rgb = bytes((255, 255, 255))

    rows = []
    white_row = light_rgb * side
    for _ in range(quiet * scale):
        rows.append(white_row)

    for r in range(n):
        line_chunks = [light_rgb * (quiet * scale)]
        for c in range(n):
            line_chunks.append((dark_rgb if matrix[r][c] else light_rgb) * scale)
        line_chunks.append(light_rgb * (quiet * scale))
        row_bytes = b"".join(line_chunks)
        for _ in range(scale):
            rows.append(row_bytes)

    for _ in range(quiet * scale):
        rows.append(white_row)

    pixel_data = GLib.Bytes.new(b"".join(rows))
    return GdkPixbuf.Pixbuf.new_from_bytes(
        pixel_data,
        GdkPixbuf.Colorspace.RGB,
        False,
        8,
        side,
        side,
        side * 3,
    )


class StudyShieldWindow(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="Study Shield")
        icon = Path(__file__).with_name("study-shield.png")
        if icon.is_file():
            self.set_icon_from_file(str(icon))
        self.set_default_size(460, 560)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        moon_bar = Gtk.HeaderBar(title=self.get_title(), show_close_button=True)
        moon_bar.get_style_context().add_class('moon')
        moon_bar.set_decoration_layout(':minimize,maximize,close')
        self.set_titlebar(moon_bar)
        moon_bar.show()

        self.state: dict = {}
        self.rendered_uri: Optional[str] = None

        try:
            provider = Gtk.CssProvider()
            provider.load_from_data(APP_CSS)
            screen = Gdk.Screen.get_default()
            if screen is not None:
                Gtk.StyleContext.add_provider_for_screen(
                    screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
                )
        except Exception:
            pass

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.set_border_width(20)
        self.add(outer)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        card.get_style_context().add_class("card")
        outer.pack_start(card, True, True, 0)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label(label="Study Shield", xalign=0)
        title.get_style_context().add_class("title-label")
        sub = Gtk.Label(label="Brave YouTube-Only Laptop Lock", xalign=0)
        sub.get_style_context().add_class("sub-label")
        title_box.pack_start(title, False, False, 0)
        title_box.pack_start(sub, False, False, 0)
        header.pack_start(title_box, True, True, 0)

        self.status_pill = Gtk.Label(label="...")
        self.status_pill.set_valign(Gtk.Align.CENTER)
        header.pack_end(self.status_pill, False, False, 0)
        card.pack_start(header, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        card.pack_start(self.stack, True, True, 0)

        self._build_setup_view()
        self._build_inactive_view()
        self._build_active_view()

        self.feedback_label = Gtk.Label(label="")
        self.feedback_label.set_line_wrap(True)
        self.feedback_label.set_max_width_chars(46)
        card.pack_end(self.feedback_label, False, False, 0)

        GLib.timeout_add(1000, self._on_tick)

    def _build_setup_view(self) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        desc = Gtk.Label(
            label="Scan this QR code in Google Authenticator, then enter the 6-digit code to pair. "
                  "The shield starts OFF until you manually activate it.",
            xalign=0,
        )
        desc.set_line_wrap(True)
        desc.get_style_context().add_class("sub-label")
        box.pack_start(desc, False, False, 0)

        self.qr_image = Gtk.Image()
        self.qr_image.set_halign(Gtk.Align.CENTER)
        box.pack_start(self.qr_image, False, False, 0)

        self.secret_label = Gtk.Label(label="----")
        self.secret_label.set_selectable(True)
        self.secret_label.get_style_context().add_class("secret-label")
        box.pack_start(self.secret_label, False, False, 0)

        self.setup_entry = Gtk.Entry()
        self.setup_entry.set_placeholder_text("000000")
        self.setup_entry.set_max_length(6)
        self.setup_entry.set_alignment(0.5)
        self.setup_entry.get_style_context().add_class("otp-entry")
        self.setup_entry.connect("activate", self._on_complete_setup)
        box.pack_start(self.setup_entry, False, False, 0)

        btn = Gtk.Button(label="Verify & Pair Authenticator")
        btn.get_style_context().add_class("btn-primary")
        btn.connect("clicked", self._on_complete_setup)
        box.pack_start(btn, False, False, 0)

        self.stack.add_named(box, "setup")

    def _build_inactive_view(self) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)

        info = Gtk.Label(
            label="Normal Mode — Everything is unrestricted for your mom or regular laptop use.\n\n"
                  "When you sit down to study, click Activate below. Literally ONLY youtube.com inside "
                  "Brave and this Study Shield window will be allowed; every other app and website will "
                  "close immediately until you enter 3 sequential Google Authenticator codes.",
            xalign=0,
        )
        info.set_line_wrap(True)
        info.get_style_context().add_class("info-box")
        box.pack_start(info, False, False, 0)

        activate_btn = Gtk.Button(label="Activate Study Shield")
        activate_btn.get_style_context().add_class("btn-primary")
        activate_btn.connect("clicked", self._on_activate)
        box.pack_start(activate_btn, False, False, 0)

        rotate_btn = Gtk.Button(label="Rotate Google Authenticator Key")
        rotate_btn.get_style_context().add_class("btn-secondary")
        rotate_btn.connect("clicked", self._on_reset_key)
        box.pack_end(rotate_btn, False, False, 0)

        self.stack.add_named(box, "inactive")

    def _build_active_view(self) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)

        banner = Gtk.Label(
            label="Study Shield is running in the background (systemd daemon).\n"
                  "Closing this window will NOT turn it off. Literally only youtube.com on Brave is allowed.",
            xalign=0,
        )
        banner.set_line_wrap(True)
        banner.get_style_context().add_class("info-box")
        box.pack_start(banner, False, False, 0)

        steps_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        steps_row.set_homogeneous(True)
        self.step_labels = []
        for idx in range(1, 4):
            lbl = Gtk.Label(label=f"Code {idx}/3")
            lbl.get_style_context().add_class("step-chip")
            steps_row.pack_start(lbl, True, True, 0)
            self.step_labels.append(lbl)
        box.pack_start(steps_row, False, False, 0)

        self.active_hint = Gtk.Label(label="Enter Code 1 of 3 from Google Authenticator to start disabling.", xalign=0)
        self.active_hint.set_line_wrap(True)
        self.active_hint.get_style_context().add_class("sub-label")
        box.pack_start(self.active_hint, False, False, 0)

        self.disable_entry = Gtk.Entry()
        self.disable_entry.set_placeholder_text("000000")
        self.disable_entry.set_max_length(6)
        self.disable_entry.set_alignment(0.5)
        self.disable_entry.get_style_context().add_class("otp-entry")
        self.disable_entry.connect("activate", self._on_submit_disable_code)
        box.pack_start(self.disable_entry, False, False, 0)

        self.submit_disable_btn = Gtk.Button(label="Verify Code (1 of 3)")
        self.submit_disable_btn.get_style_context().add_class("btn-danger")
        self.submit_disable_btn.connect("clicked", self._on_submit_disable_code)
        box.pack_start(self.submit_disable_btn, False, False, 0)

        self.cancel_disable_btn = Gtk.Button(label="Cancel Disable & Stay Focused")
        self.cancel_disable_btn.get_style_context().add_class("btn-secondary")
        self.cancel_disable_btn.connect("clicked", self._on_cancel_disable)
        box.pack_start(self.cancel_disable_btn, False, False, 0)

        self.stack.add_named(box, "active")

    def _set_feedback(self, text: str, ok: bool = True) -> None:
        ctx = self.feedback_label.get_style_context()
        ctx.remove_class("feedback-ok")
        ctx.remove_class("feedback-err")
        if text:
            ctx.add_class("feedback-ok" if ok else "feedback-err")
        self.feedback_label.set_text(text)

    def _set_pill(self, text: str, css_class: str) -> None:
        ctx = self.status_pill.get_style_context()
        for cls in ("pill-off", "pill-on", "pill-setup"):
            ctx.remove_class(cls)
        ctx.add_class(css_class)
        self.status_pill.set_text(text)

    def _render(self, state: dict) -> None:
        self.state = state
        if not state.get("paired"):
            self._set_pill("SETUP", "pill-setup")
            self.stack.set_visible_child_name("setup")
            self.secret_label.set_text(state.get("formatted_secret", ""))
            uri = state.get("otpauth_uri")
            if uri and uri != self.rendered_uri:
                self.rendered_uri = uri
                self.qr_image.set_from_pixbuf(build_qr_pixbuf(uri, 216))
            return

        if not state.get("active"):
            self._set_pill("OFF", "pill-off")
            self.stack.set_visible_child_name("inactive")
            return

        self._set_pill("ACTIVE", "pill-on")
        self.stack.set_visible_child_name("active")

        entered = int(state.get("disable_codes_entered", 0))
        req = int(state.get("required_disable_codes", 3))
        waiting = bool(state.get("waiting_next_code"))
        secs = int(state.get("seconds_to_next_code", 30))

        for i, lbl in enumerate(self.step_labels):
            ctx = lbl.get_style_context()
            for cls in ("step-chip", "step-chip-active", "step-chip-done"):
                ctx.remove_class(cls)
            if i < entered:
                ctx.add_class("step-chip-done")
                lbl.set_text(f"Code {i + 1} ✓")
            elif i == entered:
                ctx.add_class("step-chip-active")
                lbl.set_text(f"Code {i + 1}/{req}")
            else:
                ctx.add_class("step-chip")
                lbl.set_text(f"Code {i + 1}/{req}")

        next_num = min(entered + 1, req)
        if waiting:
            self.active_hint.set_text(
                f"Code {entered}/{req} verified! Wait {secs}s for Google Authenticator to generate a fresh Code #{next_num}."
            )
            self.submit_disable_btn.set_sensitive(False)
            self.submit_disable_btn.set_label(f"Next Code Ready in {secs}s...")
        else:
            self.active_hint.set_text(
                f"Enter fresh Code {next_num} of {req} from Google Authenticator (rotates in {secs}s)."
            )
            self.submit_disable_btn.set_sensitive(True)
            self.submit_disable_btn.set_label(f"Verify Code ({next_num} of {req})")

        self.cancel_disable_btn.set_visible(entered > 0)

    def refresh_state(self) -> None:
        res = send_daemon({"type": "GET_STATE"})
        if res.get("ok") and "state" in res:
            self._render(res["state"])
        else:
            self._set_pill("OFFLINE", "pill-off")
            self._set_feedback(res.get("error", "Daemon not running."), ok=False)

    def _on_tick(self) -> bool:
        if self.state.get("active"):
            self.refresh_state()
        return True

    def _on_complete_setup(self, *_args) -> None:
        code = self.setup_entry.get_text().strip()
        res = send_daemon({"type": "COMPLETE_SETUP", "code": code})
        if res.get("ok"):
            self.setup_entry.set_text("")
            self._set_feedback("Google Authenticator paired! Click Activate when ready to study.", ok=True)
            self._render(res["state"])
        else:
            self._set_feedback(res.get("error", "Pairing failed."), ok=False)
            if "state" in res:
                self._render(res["state"])

    def _on_activate(self, *_args) -> None:
        dialog = Gtk.MessageDialog(transient_for=self, modal=True,
            message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK_CANCEL,
            text="Activate Study Shield?")
        dialog.format_secondary_text("Save your work first. Other apps can close immediately and lose unsaved changes. Brave restrictions apply system-wide. You need three fresh authenticator codes to unlock.")
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        accepted = dialog.run() == Gtk.ResponseType.OK
        dialog.destroy()
        if not accepted:
            return
        res = send_daemon({"type": "ACTIVATE"})
        if res.get("ok"):
            self._set_feedback("Study Shield is ON. You can safely close this window.", ok=True)
            self._render(res["state"])
        else:
            self._set_feedback(res.get("error", "Could not activate shield."), ok=False)

    def _on_submit_disable_code(self, *_args) -> None:
        code = self.disable_entry.get_text().strip()
        res = send_daemon({"type": "SUBMIT_DISABLE_CODE", "code": code})
        self.disable_entry.set_text("")
        if res.get("ok"):
            self._set_feedback(res.get("message", "Code accepted."), ok=True)
            self._render(res["state"])
        else:
            self._set_feedback(res.get("error", "Invalid code."), ok=False)
            if "state" in res:
                self._render(res["state"])

    def _on_cancel_disable(self, *_args) -> None:
        res = send_daemon({"type": "CANCEL_DISABLE"})
        if res.get("ok"):
            self._set_feedback("Disable cancelled. Shield remains active.", ok=True)
            self._render(res["state"])

    def _on_reset_key(self, *_args) -> None:
        res = send_daemon({"type": "RESET_KEY"})
        if res.get("ok"):
            self.rendered_uri = None
            self._set_feedback("Key rotated. Scan the new QR code in Google Authenticator.", ok=True)
            self._render(res["state"])
        else:
            self._set_feedback(res.get("error", "Could not reset key."), ok=False)


def main() -> None:
    try:
        win = StudyShieldWindow()
        win.connect("destroy", Gtk.main_quit)
        win.show_all()
        win.refresh_state()
        Gtk.main()
    except Exception:
        Path("/tmp/study-shield-ui.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
