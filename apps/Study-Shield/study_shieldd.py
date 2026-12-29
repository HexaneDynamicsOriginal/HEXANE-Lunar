#!/usr/bin/env python3
"""
Study Shield Background Daemon (study-shieldd) — Strict Laptop Lockdown Mode.
Allows ONLY Brave (youtube.com only) + Study Shield UI + core Zorin/GNOME desktop shell.
Blocks literally every other GUI app on both X11 and Wayland (including Terminal, Files,
Settings, browsers, games, Flatpak, Snap, AppImage) while active.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import signal
import socket
import sys
import threading
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from study_shield_totp import (
    build_otpauth_uri,
    format_secret,
    generate_secret,
    seconds_until_next_step,
    verify_totp,
)

STATE_DIR = Path("/etc/study-shield")
STATE_FILE = STATE_DIR / "state.json"
SECRET_FILE = STATE_DIR / "secret.key"
RUN_DIR = Path("/run/study-shield")
SOCKET_PATH = RUN_DIR / "shield.sock"

BRAVE_POLICY_DIR = Path("/etc/brave/policies/managed")
BRAVE_POLICY_FILE = BRAVE_POLICY_DIR / "study_shield.json"

REQUIRED_DISABLE_CODES = 3
DISABLE_SESSION_TTL_SEC = 5 * 60
MAX_FAILED_ATTEMPTS = 5
FAIL_LOCKOUT_SEC = 30
ENFORCE_INTERVAL_SEC = 0.8

BRAVE_POLICY_CONTENT = {
    "URLBlocklist": ["http://*", "https://*"],
    "URLAllowlist": [
        "youtube.com",
        "youtu.be",
        "googlevideo.com",
        "ytimg.com",
        "ggpht.com",
        "youtube-nocookie.com",
        "accounts.google.com",
        "gstatic.com",
        "fonts.googleapis.com",
        "fonts.gstatic.com",
    ],
    "IncognitoModeAvailability": 1,
    "BrowserGuestModeEnabled": False,
    "ExtensionDeveloperModeSettings": 0,
}

# Core Zorin OS / GNOME desktop session processes that must stay alive so the desktop never crashes
ALLOWED_PREFIXES = (
    "gsd-",
    "gvfs",
    "xdg-",
    "at-spi",
    "ibus",
    "fcitx",
    "pipewire",
    "wireplumber",
    "pulseaudio",
    "dbus-",
    "gnome-shell",
    "gnome-session",
    "gnome-keyring",
    "gcr-",
    "mutter",
    "xorg",
    "xwayland",
    "polkit",
    "dconf",
    "tracker",
    "localsearch",
    "tinysparql",
    "evolution-",
    "goa-",
    "systemd",
    "snapd-desktop-integration",
)

ALLOWED_EXACT = {
    "gjs",
    "gjs-console",
    "ssh-agent",
    "gpg-agent",
    "nm-applet",
    "update-notifier",
    "im-launch",
    "startx",
    "xinit",
    "rtkit-daemon",
    "obexd",
    "maliit-keyboard",
    "orca",
}

# Explicitly blocked even if located under /usr/libexec or /usr/lib
FORCE_BLOCKED_EXACT = {
    "gnome-terminal-server",
    "gnome-terminal",
    "nautilus",
    "gnome-control-center",
    "gnome-software",
    "gnome-calculator",
    "gnome-text-editor",
    "gnome-system-monitor",
    "firefox",
    "firefox-bin",
    "firefox-esr",
    "google-chrome",
    "google-chrome-stable",
    "chromium",
    "chromium-browser",
    "msedge",
    "microsoft-edge",
    "opera",
    "vivaldi-bin",
    "discord",
    "vesktop",
    "telegram-desktop",
    "slack",
    "spotify",
    "steam",
    "steamwebhelper",
    "lutris",
    "heroic",
    "vlc",
    "mpv",
    "obs",
    "code",
    "codium",
    "libreoffice",
    "soffice.bin",
    "thunderbird",
}


class ShieldDaemon:
    def __init__(self) -> None:
        self.owner = int(os.environ['SHIELD_OWNER'])
        if self.owner < 1000:
            raise ValueError("Expected a desktop account")
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self._last_policy_json: Optional[str] = None

        STATE_DIR.mkdir(parents=True, exist_ok=True)
        os.chmod(STATE_DIR, 0o700)
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        BRAVE_POLICY_DIR.mkdir(parents=True, exist_ok=True)

        self.state = self._load_state()
        self.secret = self._load_secret()
        if not self.state.get("paired") and not self.state.get("pending_secret"):
            self.state["pending_secret"] = generate_secret(20)
            self._save_state()

        self._sync_brave_policy()

    def _default_state(self) -> dict:
        return {
            "paired": False,
            "pending_secret": None,
            "active": False,
            "activated_at": None,
            "disable_codes_entered": 0,
            "disable_last_step": -1,
            "disable_started_at": None,
            "failed_attempts": 0,
            "retry_after": 0.0,
            "blocked_kills_count": 0,
        }

    def _load_state(self) -> dict:
        if STATE_FILE.exists():
            try:
                data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
                return {**self._default_state(), **data}
            except Exception:
                pass
        return self._default_state()

    def _save_state(self) -> None:
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(STATE_FILE)

    def _load_secret(self) -> Optional[str]:
        if SECRET_FILE.exists():
            return SECRET_FILE.read_text(encoding="utf-8").strip() or None
        return None

    def _save_secret(self, secret: str) -> None:
        tmp = SECRET_FILE.with_suffix(".tmp")
        tmp.write_text(secret, encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(SECRET_FILE)
        self.secret = secret

    def _sync_brave_policy(self) -> None:
        if self.state.get("active"):
            BRAVE_POLICY_DIR.mkdir(parents=True, exist_ok=True)
            desired = json.dumps(BRAVE_POLICY_CONTENT, indent=2)
            if BRAVE_POLICY_FILE.exists():
                try:
                    if BRAVE_POLICY_FILE.read_text(encoding="utf-8") == desired:
                        return
                except OSError:
                    pass
            tmp = BRAVE_POLICY_FILE.with_suffix(".tmp")
            tmp.write_text(desired, encoding="utf-8")
            os.chmod(tmp, 0o644)
            tmp.replace(BRAVE_POLICY_FILE)
        else:
            if BRAVE_POLICY_FILE.exists():
                try:
                    BRAVE_POLICY_FILE.unlink()
                except OSError:
                    pass

    def _has_gui_env(self, pid_dir: Path) -> bool:
        try:
            env_raw = (pid_dir / "environ").read_bytes()
            return (b"DISPLAY=" in env_raw) or (b"WAYLAND_DISPLAY=" in env_raw)
        except OSError:
            return False

    def _is_allowed_name(self, name: str) -> bool:
        if name in ALLOWED_EXACT:
            return True
        return any(name.startswith(pref) for pref in ALLOWED_PREFIXES)

    def _is_blocked_process(self, pid_dir: Path) -> bool:
        try:
            st = pid_dir.stat()
            if st.st_uid != self.owner:
                return False

            cmdline_raw = (pid_dir / "cmdline").read_bytes()
            if not cmdline_raw:
                return False
            parts = [p.decode("utf-8", errors="ignore") for p in cmdline_raw.split(b"\x00") if p]
            if not parts:
                return False

            joined = " ".join(parts).lower()
            exe_path = ""
            try:
                exe_path = os.readlink(pid_dir / "exe")
            except OSError:
                pass
            exe_lower = exe_path.lower()

            # 1. Always allow Study Shield UI & daemon
            if "study_shield" in joined or "study-shield" in joined:
                return False

            # 2. Always allow Brave Browser and all its child processes
            if "brave" in exe_lower or "brave" in os.path.basename(parts[0]).lower():
                return False

            comm = ""
            try:
                comm = (pid_dir / "comm").read_text(encoding="utf-8", errors="ignore").strip().lower()
            except OSError:
                pass

            candidates = {
                os.path.basename(parts[0]).lower(),
                os.path.basename(exe_lower),
                comm,
            }
            candidates.discard("")

            # 3. Explicitly force-blocked apps (including gnome-terminal-server, nautilus, settings, etc.)
            if candidates & FORCE_BLOCKED_EXACT:
                return True

            # 4. Always allow core Zorin/GNOME desktop infrastructure
            if any(self._is_allowed_name(c) for c in candidates):
                return False

            # 5. Protect non-blocked background helpers under /usr/libexec/ (desktop portals, gsd, etc.)
            if exe_lower.startswith("/usr/libexec/"):
                return False

            # 6. Allow bare login/session shells (non-GUI subshells spawned by desktop session)
            if candidates <= {"sh", "bash", "dash", "zsh"} and not any(
                k in joined for k in ("flatpak", "/snap/", "appimage")
            ):
                return False

            # 7. STRICT MODE: Block EVERY other desktop user process with a GUI display session
            if self._has_gui_env(pid_dir):
                return True

        except (OSError, ValueError):
            return False
        return False

    def enforce_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                with self.lock:
                    active = bool(self.state.get("active"))
                if active:
                    self._sync_brave_policy()
                    killed = 0
                    for pid_dir in Path("/proc").iterdir():
                        if not pid_dir.name.isdigit():
                            continue
                        pid = int(pid_dir.name)
                        if pid == os.getpid():
                            continue
                        if not self._is_blocked_process(pid_dir):
                            continue
                        try:
                            fd = os.pidfd_open(pid)
                            try:
                                with self.lock:
                                    if self.state.get("active") and self._is_blocked_process(pid_dir):
                                        signal.pidfd_send_signal(fd, signal.SIGKILL)
                                        killed += 1
                            finally:
                                os.close(fd)
                        except OSError:
                            pass
                    if killed:
                        with self.lock:
                            self.state["blocked_kills_count"] = self.state.get("blocked_kills_count", 0) + killed
                            self._save_state()
            except Exception:
                pass
            self.stop_event.wait(ENFORCE_INTERVAL_SEC)

    def _expire_disable_session_if_needed(self, now: float) -> None:
        started = self.state.get("disable_started_at")
        if started and (now - started) > DISABLE_SESSION_TTL_SEC:
            self.state["disable_codes_entered"] = 0
            self.state["disable_last_step"] = -1
            self.state["disable_started_at"] = None
            self._save_state()

    def _public_state(self) -> dict:
        now = time.time()
        self._expire_disable_session_if_needed(now)
        current_step = int(now // 30)
        last_step = self.state.get("disable_last_step", -1)
        waiting_next_code = bool(
            self.state.get("active")
            and self.state.get("disable_codes_entered", 0) > 0
            and current_step <= last_step
        )

        out = {
            "paired": bool(self.state.get("paired")),
            "active": bool(self.state.get("active")),
            "activated_at": self.state.get("activated_at"),
            "disable_codes_entered": self.state.get("disable_codes_entered", 0),
            "required_disable_codes": REQUIRED_DISABLE_CODES,
            "waiting_next_code": waiting_next_code,
            "seconds_to_next_code": seconds_until_next_step(30, now),
            "retry_after": self.state.get("retry_after", 0.0),
            "blocked_kills_count": self.state.get("blocked_kills_count", 0),
            "server_now": now,
        }

        if not self.state.get("paired") and self.state.get("pending_secret"):
            ps = self.state["pending_secret"]
            out["pending_secret"] = ps
            out["formatted_secret"] = format_secret(ps)
            out["otpauth_uri"] = build_otpauth_uri(ps, account="Zorin-Laptop", issuer="Study Shield")
        return out

    def handle_request(self, req: dict) -> dict:
        with self.lock:
            now = time.time()
            cmd = req.get("type")

            if cmd == "GET_STATE":
                return {"ok": True, "state": self._public_state()}

            if cmd == "COMPLETE_SETUP":
                if self.state.get("paired"):
                    return {"ok": False, "error": "Already paired.", "state": self._public_state()}
                ps = self.state.get("pending_secret")
                valid, _ = verify_totp(ps, req.get("code", ""), now_ts=now)
                if not valid:
                    return {
                        "ok": False,
                        "error": "Code didn't match. Check your phone clock and try the latest 6-digit code.",
                        "state": self._public_state(),
                    }
                self._save_secret(ps)
                self.state["paired"] = True
                self.state["pending_secret"] = None
                self.state["active"] = False
                self._save_state()
                return {"ok": True, "state": self._public_state()}

            if cmd == "ACTIVATE":
                if not self.state.get("paired") or not self.secret:
                    return {"ok": False, "error": "Pair Google Authenticator first.", "state": self._public_state()}
                self.state["active"] = True
                self.state["activated_at"] = now
                self.state["disable_codes_entered"] = 0
                self.state["disable_last_step"] = -1
                self.state["disable_started_at"] = None
                self.state["failed_attempts"] = 0
                self.state["retry_after"] = 0.0
                self._save_state()
                self._sync_brave_policy()
                return {"ok": True, "state": self._public_state()}

            if cmd == "SUBMIT_DISABLE_CODE":
                if not self.state.get("active"):
                    return {"ok": False, "error": "Shield is already OFF.", "state": self._public_state()}
                self._expire_disable_session_if_needed(now)

                retry_after = self.state.get("retry_after", 0.0)
                if retry_after and now < retry_after:
                    wait_s = int(retry_after - now) + 1
                    return {
                        "ok": False,
                        "error": f"Too many wrong codes. Try again in {wait_s}s.",
                        "state": self._public_state(),
                    }

                last_step = self.state.get("disable_last_step", -1)
                current_step = int(now // 30)
                if self.state.get("disable_codes_entered", 0) > 0 and current_step <= last_step:
                    wait_s = seconds_until_next_step(30, now)
                    return {
                        "ok": False,
                        "error": f"Wait {wait_s}s for a fresh Authenticator code.",
                        "state": self._public_state(),
                    }

                valid, matched_step = verify_totp(
                    self.secret,
                    req.get("code", ""),
                    window=1,
                    now_ts=now,
                    min_step_exclusive=last_step,
                )
                if not valid or matched_step is None:
                    self.state["failed_attempts"] = self.state.get("failed_attempts", 0) + 1
                    if self.state["failed_attempts"] >= MAX_FAILED_ATTEMPTS:
                        self.state["failed_attempts"] = 0
                        self.state["retry_after"] = now + FAIL_LOCKOUT_SEC
                    self._save_state()
                    return {
                        "ok": False,
                        "error": "Invalid or reused code. Enter the latest fresh 6-digit code.",
                        "state": self._public_state(),
                    }

                self.state["failed_attempts"] = 0
                self.state["retry_after"] = 0.0
                if not self.state.get("disable_started_at"):
                    self.state["disable_started_at"] = now
                self.state["disable_codes_entered"] = self.state.get("disable_codes_entered", 0) + 1
                self.state["disable_last_step"] = matched_step

                if self.state["disable_codes_entered"] >= REQUIRED_DISABLE_CODES:
                    self.state["active"] = False
                    self.state["activated_at"] = None
                    self.state["disable_codes_entered"] = 0
                    self.state["disable_last_step"] = -1
                    self.state["disable_started_at"] = None
                    self._save_state()
                    self._sync_brave_policy()
                    return {
                        "ok": True,
                        "disabled": True,
                        "message": "3/3 codes verified! Study Shield is now OFF.",
                        "state": self._public_state(),
                    }

                self._save_state()
                entered = self.state["disable_codes_entered"]
                return {
                    "ok": True,
                    "disabled": False,
                    "message": f"Code {entered}/{REQUIRED_DISABLE_CODES} accepted. Wait for the next code.",
                    "state": self._public_state(),
                }

            if cmd == "CANCEL_DISABLE":
                self.state["disable_codes_entered"] = 0
                self.state["disable_last_step"] = -1
                self.state["disable_started_at"] = None
                self._save_state()
                return {"ok": True, "state": self._public_state()}

            if cmd == "RESET_KEY":
                if self.state.get("active"):
                    return {
                        "ok": False,
                        "error": "Disable Study Shield first before rotating your Authenticator key.",
                        "state": self._public_state(),
                    }
                if SECRET_FILE.exists():
                    SECRET_FILE.unlink()
                self.secret = None
                self.state["paired"] = False
                self.state["pending_secret"] = generate_secret(20)
                self._save_state()
                return {"ok": True, "state": self._public_state()}

            return {"ok": False, "error": "Unknown command"}

    def serve(self) -> None:
        if SOCKET_PATH.exists():
            SOCKET_PATH.unlink()

        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(SOCKET_PATH))
        os.chown(SOCKET_PATH, self.owner, -1)
        os.chmod(SOCKET_PATH, 0o600)
        server.listen(16)
        server.settimeout(1.0)

        enforcer = threading.Thread(target=self.enforce_loop, daemon=True)
        enforcer.start()

        def handle_sig(_signum, _frame):
            self.stop_event.set()

        signal.signal(signal.SIGTERM, handle_sig)
        signal.signal(signal.SIGINT, handle_sig)

        try:
            while not self.stop_event.is_set():
                try:
                    conn, _ = server.accept()
                except socket.timeout:
                    continue
                with conn:
                    conn.settimeout(5.0)
                    raw = b""
                    while len(raw) < 65536:
                        try:
                            chunk = conn.recv(4096)
                        except OSError:
                            break
                        if not chunk:
                            break
                        raw += chunk
                        if b"\n" in raw:
                            break
                    try:
                        req = json.loads(raw.decode("utf-8").strip())
                        resp = self.handle_request(req)
                    except Exception as exc:
                        resp = {"ok": False, "error": str(exc)}
                    try:
                        conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                    except OSError:
                        pass
        finally:
            server.close()
            if SOCKET_PATH.exists():
                SOCKET_PATH.unlink()


if __name__ == "__main__":
    ShieldDaemon().serve()
