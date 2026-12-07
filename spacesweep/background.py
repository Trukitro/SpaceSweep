"""Running in the background: settings, "start with Windows", and the monitor that sends notifications.

The window can be closed to the notification-area icon (tray.py) while a light monitor keeps watching:
  - USB docks/disks: a dock that connects at USB 2 although it supports USB 3, a dock that keeps
    disconnecting and reconnecting, and new disk errors in the System log;
  - free space on the system drive.
Each kind of notice has a cool-down so it never nags. The monitor's rules are pure (Monitor.*_step)
so they are tested without hardware; MonitorThread feeds them real data.
"""

import os
import shutil
import threading
import time
from collections import deque

from . import APP_NAME, fsutil, winapi

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
DEFAULTS = {"tray": True, "notify_usb": True, "notify_space": True, "space_gb": 5, "space_percent": 10}
COOLDOWN = {"repair": 6 * 3600, "usb2": 3600, "unstable": 1800, "disk_errors": 3600, "space": 6 * 3600, "back": 10 ** 9, "moved": 6 * 3600}
FLAP_WINDOW, FLAP_COUNT = 600, 3

TEXT = {
    "usb2_t": {"es": "{name} está conectado en USB 2", "en": "{name} is connected at USB 2"},
    "usb2_b": {"es": "Va hasta 10 veces más lento. Conéctalo a un puerto USB 3 (azul, rojo o USB-C, atrás). Toca para abrir el buscador de puerto.",
               "en": "Up to 10 times slower. Plug it into a USB 3 port (blue, red or USB-C, at the back). Tap to open the port finder."},
    "unstable_t": {"es": "{name} se está desconectando", "en": "{name} keeps disconnecting"},
    "unstable_b": {"es": "Se desconectó y reconectó {n} veces en 10 minutos. No copies datos ahora; revisa la corriente del dock, el cable y el puerto.",
                   "en": "It disconnected and reconnected {n} times in 10 minutes. Don't copy data now; check the dock's power, cable and port."},
    "errors_t": {"es": "Errores en discos USB", "en": "USB disk errors"},
    "errors_b": {"es": "Windows registró {n} errores o reintentos de disco en los últimos minutos{disk}. Toca para ver el diagnóstico.",
                 "en": "Windows logged {n} disk errors or retries in the last few minutes{disk}. Tap to see the diagnosis."},
    "repair_t": {"es": "{d}: necesita reparación", "en": "{d}: needs repair"},
    "repair_b": {"es": "Windows lo marcó como dañado, casi siempre porque se desconectó mientras escribía. Toca para repararlo en Dock Lab y ver por qué se cae.",
                 "en": "Windows flagged it as damaged, almost always because it dropped off during a write. Tap to repair it in Dock Lab and see why it drops."},
    "moved_t": {"es": "{d} no está: {apps} no funciona", "en": "{d} is missing: {apps} won't work"},
    "moved_b": {"es": "Moviste {n} carpeta(s) a {d} y ese disco no está conectado. Enciende o conecta el dock antes de abrir {apps}. Toca para ver tus carpetas movidas.",
                "en": "You moved {n} folder(s) to {d} and that disk isn't connected. Turn on or plug in the dock before opening {apps}. Tap to see your moved folders."},
    "space_t": {"es": "Queda poco espacio en {d}", "en": "Low disk space on {d}"},
    "space_b": {"es": "Solo {free} libres. Toca para ver qué puedes liberar.", "en": "Only {free} free. Tap to see what you can free."},
    "back_t": {"es": "SpaceSweep sigue activo", "en": "SpaceSweep is still running"},
    "back_b": {"es": "Está en el área de notificación y te avisará si algo falla en tus discos. Clic derecho en el icono para salir.",
               "en": "It's in the notification area and will warn you if something goes wrong with your disks. Right-click the icon to quit."},
}


def _lang():
    lang = fsutil.load_json("settings.json", {}).get("lang")
    return lang if lang in ("es", "en") else "es"


def text(key, **kw):
    return TEXT[key].get(_lang(), TEXT[key]["es"]).format(**kw)


def human(n):
    from .automation import human as h
    return h(n)


# ---------------------------------------------------------------- settings + start with Windows

def get_settings():
    saved = fsutil.load_json("settings.json", {}).get("background", {})
    s = {k: saved.get(k, v) for k, v in DEFAULTS.items()}
    s["startup"] = startup_enabled()
    return s


def save_settings(new):
    new = new or {}
    all_s = fsutil.load_json("settings.json", {})
    cur = {k: all_s.get("background", {}).get(k, v) for k, v in DEFAULTS.items()}
    for k in ("tray", "notify_usb", "notify_space"):
        if k in new:
            cur[k] = bool(new[k])
    for k, lo, hi in (("space_gb", 1, 500), ("space_percent", 1, 50)):
        if k in new:
            try:
                cur[k] = max(lo, min(hi, int(new[k])))
            except (TypeError, ValueError):
                pass
    all_s["background"] = cur
    fsutil.save_json("settings.json", all_s)
    if "startup" in new:
        set_startup(bool(new["startup"]))
    return get_settings()


def startup_command():
    from .automation import launcher_command
    prog, args = launcher_command("tray")
    return f'"{prog}" {args}'


def startup_enabled(value_name=APP_NAME):
    if not winapi.IS_WINDOWS:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return bool(winreg.QueryValueEx(k, value_name)[0])
    except OSError:
        return False


def set_startup(on, value_name=APP_NAME, command=None):
    """Per-user Run entry (no admin). Started that way, SpaceSweep opens hidden in the tray."""
    if not winapi.IS_WINDOWS:
        return False
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
        if on:
            winreg.SetValueEx(k, value_name, 0, winreg.REG_SZ, command or startup_command())
        else:
            try:
                winreg.DeleteValue(k, value_name)
            except OSError:
                pass
    return startup_enabled(value_name)


# ---------------------------------------------------------------- notices log (shown on the Automatic page)

def log_notice(kind, title, body):
    data = fsutil.load_json(os.path.join("history", "notices.json"), [])
    data.append({"time": time.time(), "kind": kind, "title": title, "body": body})
    fsutil.save_json(os.path.join("history", "notices.json"), data[-50:])


def notices():
    return fsutil.load_json(os.path.join("history", "notices.json"), [])[::-1]


# ---------------------------------------------------------------- the monitor's rules (pure)

class Monitor:
    """Turns observations into notices: [{"kind", "key", "title", "body", "page"}]."""

    def __init__(self, last=None):
        self.present = None        # {id: device} seen on the last USB poll (None = never polled)
        self.gone = {}             # id -> time it disappeared
        self.flaps = {}            # id -> deque of reconnect times
        self.last = dict(last or {})  # notice key -> time sent (persisted, so restarts don't repeat notices)
        self.names = {}

    def _ok(self, key, kind, now):
        if now - self.last.get(key, -10 ** 12) < COOLDOWN[kind]:
            return False
        self.last[key] = now
        return True

    def usb_step(self, devices, now):
        out = []
        cur = {d["id"]: d for d in devices}
        before = self.present or {}
        for did, d in cur.items():
            name = f"{d.get('bridge') or 'USB'} {d.get('vid')}:{d.get('pid')}"
            self.names[did] = name
            if did not in before:
                if did in self.gone:  # it came back: count a reconnect
                    q = self.flaps.setdefault(did, deque())
                    q.append(now)
                    while q and now - q[0] > FLAP_WINDOW:
                        q.popleft()
                    if len(q) >= FLAP_COUNT and self._ok("unstable:" + did, "unstable", now):
                        out.append({"kind": "unstable", "key": did, "page": "usb",
                                    "title": text("unstable_t", name=name), "body": text("unstable_b", n=len(q))})
                    self.gone.pop(did, None)
            if d.get("speed") in ("high", "full") and d.get("ss_capable") and self._ok("usb2:" + did, "usb2", now):
                out.append({"kind": "usb2", "key": did, "page": "usb",
                            "title": text("usb2_t", name=name), "body": text("usb2_b")})
        for did in before:
            if did not in cur:
                self.gone[did] = now
        self.present = cur
        return out

    def events_step(self, summary, now):
        """summary: usbdisks.summarize_events over the last few minutes."""
        n = sum(sum(v for k, v in e.items() if k != "last") for e in summary["by_disk"].values()) + summary["unmapped"]
        if n < 3 or not self._ok("disk_errors", "disk_errors", now):
            return []
        worst = max(summary["by_disk"].items(), key=lambda kv: sum(v for k, v in kv[1].items() if k != "last"), default=None)
        disk = f" (disco {worst[0]})" if worst and _lang() == "es" else (f" (disk {worst[0]})" if worst else "")
        return [{"kind": "disk_errors", "key": "events", "page": "usb", "title": text("errors_t"), "body": text("errors_b", n=n, disk=disk)}]

    def repair_step(self, letters, now):
        """letters: volumes whose dirty bit is set (Windows' "Scan and fix" prompt)."""
        return [{"kind": "repair", "key": d, "page": "dock", "title": text("repair_t", d=d), "body": text("repair_b")}
                for d in letters if self._ok("repair:" + d, "repair", now)]

    def moved_step(self, moves, now):
        """moves: mover.list_moves(). Warn once per drive (every 6 h) when linked folders point at a missing disk."""
        missing = {}
        for m in moves:
            if m.get("link", True) and not m.get("target_ok"):
                missing.setdefault(os.path.splitdrive(m["target"])[0].upper(), []).append(m)
        out = []
        for d, ms in sorted(missing.items()):
            if not self._ok("moved:" + d, "moved", now):
                continue
            apps = ", ".join(sorted({m.get("app") or os.path.basename(m["src"]) for m in ms}))
            out.append({"kind": "moved", "key": d, "page": "move", "title": text("moved_t", d=d, apps=apps),
                        "body": text("moved_b", d=d, n=len(ms), apps=apps)})
        return out

    def space_step(self, drive, usage, settings, now):
        if not usage or not usage.total:
            return []
        pct = usage.free * 100 / usage.total
        low = usage.free < settings["space_gb"] * 1024 ** 3 or pct < settings["space_percent"]
        if not low or not self._ok("space:" + drive, "space", now):
            return []
        return [{"kind": "space", "key": drive, "page": "cleanup",
                 "title": text("space_t", d=drive[:2]), "body": text("space_b", free=human(usage.free))}]


# ---------------------------------------------------------------- the monitor thread

class MonitorThread(threading.Thread):
    USB_EVERY, EVENTS_EVERY, SPACE_EVERY = 10, 300, 600

    def __init__(self, notify, tooltip=None):
        super().__init__(daemon=True, name="spacesweep-monitor")
        self.notify, self.tooltip = notify, tooltip
        self.rules = Monitor(fsutil.load_json(os.path.join("history", "monitor.json"), {}))
        self.stop_flag = threading.Event()
        self.status = {"usb": [], "space": None}

    def stop(self):
        self.stop_flag.set()

    def _emit(self, items):
        if items:
            fsutil.save_json(os.path.join("history", "monitor.json"), self.rules.last)
        for it in items:
            log_notice(it["kind"], it["title"], it["body"])
            try:
                self.notify(it["title"], it["body"], it.get("page"))
            except Exception:  # a failed notification must never stop the monitor
                pass

    def tick(self, now, do_events, do_space):
        from . import usbdisks
        s = get_settings()
        if s["notify_usb"]:
            devs = usbdisks.live()
            self.status["usb"] = devs
            items = self.rules.usb_step(devs, now)
            if do_events and devs:
                items += self.rules.events_step(usbdisks.recent_events(minutes=10), now)
            if do_events:
                from . import diskrepair, mover
                items += self.rules.repair_step(diskrepair.dirty_letters(), now)
                # Ask Windows which letters answer (3 s limit each) instead of touching a dock disk that hangs.
                present = {d["letter"].upper() for d in winapi.list_drives()}
                moves = [dict(r, target_ok=os.path.splitdrive(r["target"])[0][:1].upper() in present)
                         for r in fsutil.load_json(mover.RECORDS, [])]
                items += self.rules.moved_step(moves, now)
            self._emit(items)
        if do_space:
            drive = os.environ.get("SystemDrive", "C:") + "\\"
            try:
                u = shutil.disk_usage(drive)
            except OSError:
                u = None
            self.status["space"] = {"drive": drive, "free": u.free if u else None}
            if s["notify_space"]:
                self._emit(self.rules.space_step(drive, u, s, now))
        if self.tooltip:
            self.tooltip(self.summary())

    def summary(self):
        parts = [APP_NAME]
        sp = self.status.get("space")
        if sp and sp["free"] is not None:
            parts.append(f"{sp['drive'][:2]} {human(sp['free'])} " + ("libres" if _lang() == "es" else "free"))
        for d in self.status.get("usb") or []:
            speed = {"super": "USB 3", "superplus": "USB 3.1", "high": "USB 2", "full": "USB 1"}.get(d.get("speed"), "?")
            parts.append(f"{d.get('bridge') or 'USB'}: {speed}")
        return " · ".join(parts)[:127]

    def run(self):
        self.stop_flag.wait(8)  # let the window finish loading first
        last_events = last_space = 0
        while not self.stop_flag.is_set():
            now = time.time()
            do_events = now - last_events >= self.EVENTS_EVERY
            do_space = now - last_space >= self.SPACE_EVERY
            try:
                self.tick(now, do_events, do_space)
            except Exception:
                pass
            if do_events:
                last_events = now
            if do_space:
                last_space = now
            self.stop_flag.wait(self.USB_EVERY)
