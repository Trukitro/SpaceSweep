"""Will the app still work after its folder moves to another drive?

A junction keeps the old path, so programs find their files, but only while the
other drive is there. A USB dock that is off, asleep or disconnecting turns the
junction into a dead end, and whatever lived in that folder disappears with it:
compilers on PATH (cargo, rustc, adb), engines an app loads at start-up, or the
settings file it reads when it opens. This module answers, before moving:

- what the folder holds: programs (exe/dll, PATH entries, services), settings
  files, caches or plain data, and how recently it was used;
- what the target is: dock/USB or internal, SSD or spinning disk, and whether it
  disconnected or was flagged for repair in the last 7 days, or lost writes in the last 30;
- a verdict (ok / caution / danger / block), the reasons in plain language, and
  safer sub-folders to move instead (the cache, not the whole tool);
- quick checks that prove the app still works (``cargo --version``) which
  ``mover.move`` runs before and after the swap, undoing the move if they fail.
"""

import hashlib
import os
import random
import re
import subprocess
import time

from . import fsutil, winapi

DAY = 86400
EXE_EXT = {".exe", ".dll", ".sys", ".node", ".pyd", ".com", ".bat", ".cmd", ".ps1"}
CONFIG_EXT = {".toml", ".json", ".ini", ".properties", ".xml", ".config", ".yaml", ".yml", ".cfg", ".conf"}
CONFIG_NAMES = {"credentials", "config", "settings", "env", "gradle.properties", "init.d"}
AI_EXT = {".gguf", ".safetensors", ".ckpt"}
AI_MIN = 200 * 1024 * 1024    # a model file; smaller ones are samples or adapters
COLD_DAYS = 30
LOST_DAYS = 30
INSPECT_LIMIT = 300_000       # files walked at most when inspecting a folder
CACHE_TTL = 900
SMOKE_TIMEOUT = 60
_cache = {}


def _home(*p):
    return os.path.join(os.path.expanduser("~"), *p)


def _local(*p):
    return os.path.join(os.environ.get("LOCALAPPDATA", ""), *p)


def profiles():
    """Known folders. role: runtime (programs run from it), config (holds settings), cache (re-downloadable), data."""
    cargo_bin = _home(".cargo", "bin")
    cargo = [[os.path.join(cargo_bin, "cargo.exe"), "--version"]]
    rustc = [[os.path.join(cargo_bin, "rustc.exe"), "--version"]]
    adb = [[_local("Android", "Sdk", "platform-tools", "adb.exe"), "version"]]
    return [
        {"path": _home(".cargo"), "app": "Rust (cargo)", "roles": ["runtime", "config"], "hot": True,
         "config": ["config.toml", "config", "credentials.toml", "credentials", "env"], "safer": ["registry", "git"], "smoke": cargo},
        {"path": _home(".cargo", "registry"), "app": "Rust (cargo)", "roles": ["cache"], "hot": True, "smoke": cargo},
        {"path": _home(".cargo", "git"), "app": "Rust (cargo)", "roles": ["cache"], "hot": True, "smoke": cargo},
        {"path": _home(".rustup"), "app": "Rust (rustup)", "roles": ["runtime", "config"], "hot": True,
         "config": ["settings.toml"], "safer": ["downloads"], "smoke": rustc},
        {"path": _home(".rustup", "toolchains"), "app": "Rust (rustc)", "roles": ["runtime"], "hot": True, "smoke": rustc},
        {"path": _home(".gradle"), "app": "Gradle / Android Studio", "roles": ["runtime", "config"], "hot": True,
         "config": ["gradle.properties", "init.d", "init.gradle"], "safer": ["caches"]},
        {"path": _home(".gradle", "caches"), "app": "Gradle / Android Studio", "roles": ["cache"], "hot": True},
        {"path": _local("Android", "Sdk"), "app": "Android SDK (adb, emulator)", "roles": ["runtime"], "hot": True,
         "safer": ["system-images", "sources"], "smoke": adb},
        {"path": _local("Android", "Sdk", "system-images"), "app": "Android emulator", "roles": ["data"], "hot": False, "smoke": adb},
        {"path": _local("Android", "Sdk", "sources"), "app": "Android Studio", "roles": ["cache"], "hot": False},
        {"path": _home(".lmstudio", "extensions"), "app": "LM Studio", "roles": ["runtime"], "hot": True, "prefer": _home(".lmstudio", "models")},
        {"path": _home(".lmstudio", "models"), "app": "LM Studio", "roles": ["data"], "hot": False},
        {"path": _home(".ollama", "models"), "app": "Ollama", "roles": ["data"], "hot": False},
        {"path": _home(".cache", "huggingface"), "app": "Hugging Face", "roles": ["cache"], "hot": False},
        {"path": _home(".m2"), "app": "Maven", "roles": ["config", "cache"], "hot": True,
         "config": ["settings.xml", "settings-security.xml"], "safer": ["repository"]},
        {"path": _home(".m2", "repository"), "app": "Maven", "roles": ["cache"], "hot": True},
        {"path": _home(".cache", "lm-studio", "models"), "app": "LM Studio", "roles": ["data"], "hot": False},
        {"path": _home(".nuget", "packages"), "app": "NuGet / .NET", "roles": ["cache"], "hot": True},
    ]


def _key(p):
    return os.path.normcase(os.path.normpath(os.path.abspath(p))) if p else ""


def profile_for(src):
    k = _key(src)
    return next((p for p in profiles() if _key(p["path"]) == k), None)


# ---------------------------------------------------------------- the folder

def _path_entries():
    return [e for e in os.environ.get("PATH", "").split(os.pathsep) if e.strip()]


def _under(child, parent):
    c, p = _key(child), _key(parent)
    return c == p or c.startswith(p + os.sep)


def _processes_under(src):
    """Running programs whose exe lives in src (they hold files open and break if moved)."""
    if not winapi.IS_WINDOWS:
        return []
    script = ("Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath } | "
              "ForEach-Object { $_.ExecutablePath }")
    rc, out = winapi.run_hidden(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=60)
    return sorted({os.path.basename(line.strip()) for line in out.splitlines() if line.strip() and _under(line.strip(), src)})


def inspect(src, job=None, now=None):
    """What a folder holds. Cached for a few minutes (walking an SDK takes a while)."""
    src = os.path.abspath(src)
    hit = _cache.get(_key(src))
    if hit and time.time() - hit["time"] < CACHE_TTL:
        return hit
    now = now or time.time()
    exes = files = models = 0
    size = 0
    newest = 0.0
    for _, fsize, mtime, name in fsutil.walk_files(fsutil.long_path(src), job):
        files += 1
        size += fsize
        newest = max(newest, mtime)
        if os.path.splitext(name)[1].lower() in EXE_EXT:
            exes += 1
        if fsize >= AI_MIN and os.path.splitext(name)[1].lower() in AI_EXT:
            models += 1
        if files >= INSPECT_LIMIT:
            break
    top_config = []
    try:
        for e in os.scandir(src):
            low = e.name.lower()
            if (e.is_file() and (os.path.splitext(low)[1] in CONFIG_EXT or low in CONFIG_NAMES)) or (e.is_dir() and low in CONFIG_NAMES):
                top_config.append(e.name)
    except OSError:
        pass
    prof = profile_for(src)
    on_path = [e for e in _path_entries() if _under(e, src)]
    res = {"src": src, "time": time.time(), "files": files, "size": size, "exes": exes, "models": models,
           "used_days": max(0, int((now - newest) // DAY)) if newest else None,
           "config": ([c for c in prof.get("config", []) if os.path.exists(os.path.join(src, c))] if prof else top_config)[:8],
           "on_path": on_path, "running": _processes_under(src),
           "app": (prof or {}).get("app"), "roles": list((prof or {}).get("roles", [])), "hot": bool((prof or {}).get("hot")),
           "safer": [], "prefer": (prof or {}).get("prefer"), "smoke": smoke_commands(src)}
    if not prof:
        roles = []
        if exes >= 3 or on_path:
            roles.append("runtime")
        if top_config:
            roles.append("config")
        res["roles"] = roles or ["data"]
        res["hot"] = res["used_days"] is not None and res["used_days"] <= 7 and "runtime" in roles
    else:
        if on_path and "runtime" not in res["roles"]:
            res["roles"].append("runtime")
        if "config" in res["roles"] and not res["config"]:
            res["roles"].remove("config")
    for sub in (prof or {}).get("safer", []):
        p = os.path.join(src, sub)
        if os.path.isdir(p) and not fsutil.is_link_path(p):
            res["safer"].append(p)
    _cache[_key(src)] = res
    return res


def quick(src):
    """What a known folder is, without walking it (for the suggestion list)."""
    prof = profile_for(src) or {}
    on_path = [e for e in _path_entries() if _under(e, src)]
    roles = list(prof.get("roles", ["data"]))
    config = [c for c in prof.get("config", []) if os.path.exists(os.path.join(src, c))]
    if "config" in roles and not config:
        roles.remove("config")
    if on_path and "runtime" not in roles:
        roles.append("runtime")
    return {"app": prof.get("app"), "roles": roles, "hot": bool(prof.get("hot")), "on_path": on_path, "config": config,
            "smoke": smoke_commands(src)}


# ---------------------------------------------------------------- the drives

PHYS_PS = r"""
$ErrorActionPreference='SilentlyContinue'
ConvertTo-Json -Compress -InputObject @(Get-PhysicalDisk | ForEach-Object { [pscustomobject]@{ number=[int]$_.DeviceId; media="$($_.MediaType)"; bus="$($_.BusType)" } })
"""


# 50: "Delayed Write Failed" (data the program believed saved never reached the disk). 137/140: NTFS log not flushed.
LOST_PS = r"""
$ev=@()
foreach($p in 'Ntfs','Microsoft-Windows-Ntfs'){ $ev+=Get-WinEvent -FilterHashtable @{LogName='System';ProviderName=$p;Id=50,137,140;StartTime=(Get-Date).AddDays(-%d)} -MaxEvents 500 -ErrorAction SilentlyContinue }
ConvertTo-Json -InputObject @($ev | ForEach-Object {[pscustomobject]@{time=$_.TimeCreated.ToString('s');msg=$_.Message}}) -Compress
"""


def parse_lost(rows, now=None):
    """Lost-write events -> {letter: {"lost_writes": n, "lost_days": days since the last one}}. Events without a letter are ignored."""
    from datetime import datetime
    now = now or datetime.now()
    out = {}
    for r in rows or []:
        m = re.search(r"\b([A-Z]):", r.get("msg") or "")
        if not m:
            continue
        try:
            days = max(0, (now - datetime.fromisoformat(r["time"])).days)
        except (KeyError, ValueError):
            continue
        e = out.setdefault(m.group(1), {"lost_writes": 0, "lost_days": days})
        e["lost_writes"] += 1
        e["lost_days"] = min(e["lost_days"], days)
    return out


def drives(job=None):
    """{letter: {usb, media, model, dirty, remounts, repair_requests, lost_writes, fs, free}} for every volume with a letter."""
    from . import diskrepair, usbdisks
    if job:
        job.update(progress=-1, current="Discos")
    vols = usbdisks._ps(diskrepair.VOLUMES_PS, 40) or []
    phys = {p.get("number"): p for p in usbdisks._ps(PHYS_PS, 40) or []}
    if job:
        job.update(current="Registro de Windows")
    ntfs_rows = usbdisks._ps(diskrepair.NTFS_PS % diskrepair.DAYS, 60)
    lost_rows = usbdisks._ps(LOST_PS % LOST_DAYS, 60)
    ntfs, lost = diskrepair.parse_ntfs(ntfs_rows or []), parse_lost(lost_rows)
    out = {}
    for v in vols:
        letter = (v.get("letter") or "").upper()[:1]
        if not letter:
            continue
        p = phys.get(v.get("number"), {})
        bus = (p.get("bus") or v.get("bus") or "").upper()
        media = (p.get("media") or "").upper()
        n = ntfs.get(letter, {})
        out[letter] = {"letter": letter, "usb": bus == "USB", "bus": bus,
                       "media": "ssd" if media == "SSD" else "hdd" if media == "HDD" else "unknown",
                       "known": ntfs_rows is not None and lost_rows is not None,  # did Windows answer about its record?
                       "model": (v.get("model") or "").strip(), "fs": v.get("fs"), "free": v.get("free"),
                       "dirty": bool(v.get("dirty")), "remounts": n.get("remounts", 0), "repair_requests": n.get("repair_requests", 0),
                       **lost.get(letter, {"lost_writes": 0, "lost_days": None})}
    return out


def rank(drive):
    """Lower is better as a home for a moved folder: internal SSD, internal HDD, then USB."""
    return (drive.get("usb", False), drive.get("media") != "ssd", drive.get("media") == "unknown")


def tier(info):
    """fast: programs, build caches and AI models, read all the time or in one go. cold: untouched for a month. any: the rest."""
    if info.get("hot") or info.get("models") or {"runtime", "config"} & set(info.get("roles") or []):
        return "fast"
    return "cold" if (info.get("used_days") or 0) >= COLD_DAYS else "any"


def best_drive(info, drive_map, margin=512 * 1024 * 1024):
    """Letter of the best home for a folder, or None. Cold data goes to slow disks so the SSD stays free for what needs it."""
    kind = tier(info)
    src = os.path.splitdrive(info["src"])[0][:1].upper()
    system = os.environ.get("SystemDrive", "C:")[0].upper()
    ok = [d for d in drive_map.values()
          if d["letter"] not in (src, system) and (d.get("fs") or "").upper() == "NTFS" and not d.get("dirty")
          and not d.get("repair_requests") and (d.get("free") or 0) > info.get("size", 0) + margin]
    if kind == "cold":
        def key(d):
            recent = d.get("lost_writes", 0) and (d.get("lost_days") or 0) < 7
            return bool(recent), d.get("remounts", 0) >= 2, d.get("media") == "ssd", -(d.get("free") or 0)
    else:
        def key(d):
            return bool(d.get("lost_writes", 0)), *rank(d), -(d.get("free") or 0)
    return min(ok, key=key)["letter"] if ok else None


# ---------------------------------------------------------------- the verdict

def _r(key, es, en, **kw):
    return {"key": key, "es": es.format(**kw), "en": en.format(**kw)}


def assess(info, drive):
    """(level, reasons). level: ok < caution < danger (needs an explicit OK) < block (refused)."""
    app = info.get("app") or os.path.basename(info["src"].rstrip("\\/"))
    roles = set(info.get("roles") or [])
    usb = drive.get("usb")
    level = "ok"
    reasons = []

    def up(new):
        nonlocal level
        order = ["ok", "caution", "danger", "block"]
        if order.index(new) > order.index(level):
            level = new

    d = drive.get("letter", "?") + ":"
    flaps = drive.get("remounts", 0)
    if drive.get("dirty") or drive.get("repair_requests", 0) >= 1:
        up("block")
        reasons.append(_r("repair",
                          "Windows marcó {d} para reparar esta semana ({n} veces). Un enlace a un disco así puede dejar a la app sin sus archivos en cualquier momento. Repáralo en Dock Lab o elige otro disco.",
                          "Windows flagged {d} for repair this week ({n} times). A link to such a disk can leave the app without its files at any moment. Repair it in Dock Lab or pick another disk.",
                          d=d, n=max(1, drive.get("repair_requests", 0))))
    elif flaps >= 2 and ({"runtime", "config"} & roles or info.get("on_path")):
        up("block")
        reasons.append(_r("flaky_runtime",
                          "{d} se desconectó {n} veces esta semana. Programas o configuración en ese disco fallarían cada vez que se caiga: elige un disco interno.",
                          "{d} disconnected {n} times this week. Programs or settings on that disk would fail every time it drops: pick an internal disk.",
                          d=d, n=flaps))
    elif flaps >= 2:
        up("caution")
        reasons.append(_r("flaky", "{d} se desconectó {n} veces esta semana: mientras esté desconectado, estos archivos no estarán.",
                          "{d} disconnected {n} times this week: while it's gone, these files won't be there.", d=d, n=flaps))
    if drive.get("lost_writes"):
        n, ago = drive["lost_writes"], drive.get("lost_days") or 0
        if {"runtime", "config"} & roles or info.get("on_path"):
            up("block")
            reasons.append(_r("lost_runtime",
                              "Windows no pudo guardar datos en {d} {n} veces en 30 días (la última, hace {ago} días). No es sitio para programas ni configuración: elige otro disco.",
                              "Windows failed to save data on {d} {n} times in 30 days (last one {ago} days ago). Not a place for programs or settings: pick another disk.",
                              d=d, n=n, ago=ago))
        else:
            up("danger" if ago < 7 else "caution")
            reasons.append(_r("lost_writes",
                              "Windows no pudo guardar datos en {d} {n} veces en 30 días (la última, hace {ago} días). La copia se comprueba entera, pero no dejes ahí tu única copia de algo irremplazable.",
                              "Windows failed to save data on {d} {n} times in 30 days (last one {ago} days ago). The copy is fully checked, but don't keep your only copy of something irreplaceable there.",
                              d=d, n=n, ago=ago))
    if info.get("running"):
        up("block")
        reasons.append(_r("running", "Está abierto: {p}. Ciérralo antes de mover.", "In use: {p}. Close it before moving.",
                          p=", ".join(info["running"][:4])))
    if usb and ("runtime" in roles or info.get("on_path")):
        up("danger")
        tools = ", ".join(os.path.basename(p) or p for p in info.get("on_path", [])[:3])
        reasons.append(_r("usb_runtime",
                          "Aquí hay programas que {app} ejecuta{t}. Si el dock se apaga, se duerme o se desconecta, {app} deja de funcionar hasta que vuelva.",
                          "{app} runs programs from here{t}. If the dock is off, asleep or disconnected, {app} stops working until it's back.",
                          app=app, t=(f" (en el PATH: {tools})" if tools else "")))
        reasons[-1]["en"] = reasons[-1]["en"].replace("(en el PATH:", "(on PATH:")
    if usb and "config" in roles:
        up("danger")
        reasons.append(_r("usb_config",
                          "La configuración ({c}) se movería al dock: con el dock apagado, {app} arrancaría como si fuera la primera vez o daría error.",
                          "Settings ({c}) would move to the dock: with the dock off, {app} would start as if new, or fail.",
                          c=", ".join(info.get("config") or ["…"]), app=app))
    elif "config" in roles and info.get("config"):
        up("caution")
        reasons.append(_r("config", "Incluye configuración ({c}). Viaja con la carpeta y sigue en la misma ruta gracias al enlace.",
                          "Includes settings ({c}). They travel with the folder and stay at the same path through the link.",
                          c=", ".join(info["config"])))
    if usb and info.get("hot") and not ({"runtime", "config"} & roles):
        up("danger")
        reasons.append(_r("usb_hot", "{app} la usa en cada compilación: con el dock apagado o desconectado, compilar falla hasta que vuelva.",
                          "{app} uses it on every build: with the dock off or disconnected, builds fail until it's back.", app=app))
    elif usb and not ({"runtime", "config"} & roles):
        up("caution")
        reasons.append(_r("usb_data", "Si el dock está apagado, {app} no encontrará estos archivos hasta que lo conectes. No se pierde nada.",
                          "If the dock is off, {app} won't find these files until you plug it in. Nothing is lost.", app=app))
    if info.get("hot") and (usb or drive.get("media") == "hdd"):
        up("caution")
        reasons.append({"key": "slow",
                        "es": f"{app} la usa en cada compilación o arranque; en {'un disco del dock' if usb else 'un disco mecánico'} irá más lento que en C:.",
                        "en": f"{app} uses it on every build or launch; on {'a dock disk' if usb else 'a spinning disk'} it will be slower than on C:."})
    elif info.get("models") and (usb or drive.get("media") == "hdd"):
        up("caution")
        reasons.append(_r("slow_ai", "Tiene modelos de IA: se leen enteros al cargarlos, así que desde {d} tardarán bastante más que desde un SSD interno.",
                          "It holds AI models: they are read whole when loaded, so from {d} they take much longer than from an internal SSD.", d=d))
    if tier(info) == "cold" and drive.get("media") == "ssd" and not usb:
        reasons.append(_r("cold", "Nadie la toca hace {n} días: un disco de archivo sirve igual y deja {d} para lo que necesita velocidad.",
                          "Untouched for {n} days: an archive disk does the job and keeps {d} for what needs speed.", n=info["used_days"], d=d))
    if info.get("used_days") is not None and info["used_days"] <= 2 and level in ("ok", "caution"):
        reasons.append(_r("recent", "Se usó hace {n} días.", "Used {n} days ago.", n=info["used_days"]))
    if info.get("safer"):
        reasons.append(_r("safer", "Más seguro: mueve solo {s}. Lo pesado sale de C: y los programas y la configuración se quedan.",
                          "Safer: move only {s}. The bulk leaves C: while the programs and settings stay.",
                          s=", ".join(os.path.basename(p) for p in info["safer"])))
    if info.get("prefer"):
        reasons.append(_r("prefer", "Si buscas espacio, mueve mejor {p}: son solo datos.", "For space, move {p} instead: it's only data.",
                          p=fsutil_pretty(info["prefer"])))
    if info.get("smoke"):
        reasons.append(_r("smoke", "Después de mover pruebo {c}. Si deja de funcionar, deshago el movimiento solo.",
                          "After moving I run {c}. If it stops working, the move is undone automatically.",
                          c=", ".join(" ".join([os.path.basename(c[0])] + c[1:]) for c in info["smoke"])))
    return level, reasons


def assess_archive(info, drive):
    """Verdict for putting a folder away without a link: only the disk's health and open programs matter."""
    plain = {**info, "roles": ["data"], "hot": False, "on_path": [], "config": [], "smoke": [], "safer": [], "prefer": None, "models": 0}
    reasons = [r for r in assess(plain, drive)[1] if r["key"] in ("repair", "running", "flaky", "lost_writes", "cold")]
    found = {r["key"] for r in reasons}
    level = "block" if found & {"repair", "running"} else "caution" if found & {"flaky", "lost_writes"} else "ok"
    if info.get("on_path"):
        level = "block"
        reasons.insert(0, _r("path", "Está en el PATH: sin enlace, esos programas dejarían de encontrarse.",
                             "It's on PATH: without a link those programs would no longer be found."))
    return level, reasons


def reasons_text(reasons, lang="es"):
    return " ".join(r[lang] for r in reasons if r["key"] not in ("safer", "prefer", "smoke", "recent", "cold"))


def fsutil_pretty(p):
    home = os.path.expanduser("~")
    return "~" + p[len(home):] if _key(p).startswith(_key(home)) else p


# ---------------------------------------------------------------- proving it still works

def smoke_commands(src):
    """Commands that show the app works, for folders we know. Only programs that exist."""
    prof = profile_for(src)
    return [c for c in (prof or {}).get("smoke", []) if os.path.isfile(c[0])]


def run_smoke(cmds):
    """[(cmd, ok, output)]."""
    out = []
    for cmd in cmds:
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=SMOKE_TIMEOUT,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            ok = res.returncode == 0
            text = ((res.stdout or "") + (res.stderr or "")).strip()
        except (OSError, subprocess.SubprocessError) as exc:
            ok, text = False, str(exc)
        out.append({"cmd": " ".join([os.path.basename(cmd[0])] + cmd[1:]), "ok": ok, "output": text[:300]})
    return out


def sample_files(root, n=24, seed=None):
    """Relative paths of the largest files plus a random handful: enough to catch a bad copy or a dead link."""
    allf = [(p, s) for p, s, _, _ in fsutil.walk_files(fsutil.long_path(root))]
    allf.sort(key=lambda x: -x[1])
    pick = allf[: n // 2]
    rest = allf[n // 2:]
    rnd = random.Random(seed)
    pick += rnd.sample(rest, min(len(rest), n - len(pick)))
    base = fsutil.long_path(root)
    return [os.path.relpath(p, base) for p, _ in pick]


def digest(path, limit=64 * 1024 * 1024):
    h = hashlib.blake2b(digest_size=16)
    with open(fsutil.long_path(path), "rb") as f:
        left = limit
        while left > 0:
            chunk = f.read(min(1 << 20, left))
            if not chunk:
                break
            h.update(chunk)
            left -= len(chunk)
    return h.hexdigest()


def digests(root, rels):
    return {r: digest(os.path.join(root, r)) for r in rels}
