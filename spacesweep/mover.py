"""Move a heavy folder to another drive and leave a directory junction behind.

Programs keep using the old path (C:\\Users\\me\\.lmstudio\\models) while the bytes
live on another drive (J:\\SpaceSweep\\...). Junctions need no administrator rights.

Order of operations, so a failure at any step leaves the original untouched:
  1. checks: not protected, not a link, target drive is NTFS and has room
  2. lock test: rename the folder and back (fails if a program has files open)
  3. copy everything to the target, then verify file count and total bytes
  4. rename the original to "<name>.spacesweep-old" (instant, same drive)
  5. create the junction; if that fails, rename the original back
  6. only now delete the old copy

Since 1.7 the move is also checked against what the folder holds and where it goes
(movesafety): it is refused on a disk Windows flagged for repair, needs an explicit OK
when the app would break with the dock off, compares the content of a sample of files
before the swap and through the link after it, and runs the app's own quick check
(``cargo --version``...) before and after. If the app worked before and not after,
everything is put back as it was.
"""

import ctypes
import os
import shutil
import time

from . import fsutil, winapi
from .fsutil import is_link_path, long_path

RECORDS = "moves.json"
OLD_SUFFIX = ".spacesweep-old"
MARGIN = 512 * 1024 * 1024


def _fs_type(root):
    if not winapi.IS_WINDOWS:
        return "unknown"
    buf = ctypes.create_unicode_buffer(64)
    ok = winapi._kernel32.GetVolumeInformationW(root, None, 0, None, None, None, buf, 64)
    return buf.value if ok else ""


def _drive(path):
    return os.path.splitdrive(os.path.abspath(path))[0].upper()


def check(src, dest_root, link=True):
    """Return (size, files, target) or raise ValueError with a user-facing reason.

    link=False ("archive") moves the data without leaving a junction: the right choice for USB disks,
    which may be disconnected, and the only one for non-NTFS targets (exFAT/FAT32).
    """
    src = os.path.abspath(src)
    if not os.path.isdir(src):
        raise ValueError("La carpeta no existe / folder not found")
    if is_link_path(src):
        raise ValueError("Ya es un enlace (¿ya se movió?) / already a link")
    fsutil.check_deletable(src)
    for p in (os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", ""), os.environ.get("SystemRoot", "")):
        if p and os.path.normcase(src).startswith(os.path.normcase(p) + os.sep):
            raise ValueError("No se mueven carpetas de Program Files ni de Windows / Program Files and Windows are not moved")
    dest_root = os.path.abspath(dest_root)
    if _drive(dest_root) == _drive(src):
        raise ValueError("Elige otro disco / pick a different drive")
    fs = _fs_type(_drive(dest_root) + "\\")
    if link and winapi.IS_WINDOWS and fs.upper() != "NTFS":
        raise ValueError(f"El disco destino es {fs or '?'}; los enlaces necesitan NTFS / target must be NTFS")
    size, files = fsutil.dir_size(long_path(src))
    if shutil.disk_usage(_drive(dest_root) + "\\").free < size + MARGIN:
        raise ValueError("No hay espacio suficiente en el disco destino / not enough space on the target drive")
    target = fsutil.unique_target(os.path.join(dest_root, os.path.basename(src.rstrip("\\/")) or "folder"))
    return size, files, target


def _has_links(root):
    stack = [root]
    while stack:
        cur = stack.pop()
        with os.scandir(cur) as it:
            for e in it:
                if fsutil.is_link_entry(e):
                    return True
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
    return False


def _copy_tree(src, dst, job, total):
    done = 0
    for cur, dirs, files in os.walk(long_path(src)):
        rel = os.path.relpath(cur, long_path(src))
        out = os.path.join(long_path(dst), rel) if rel != "." else long_path(dst)
        os.makedirs(out, exist_ok=True)
        for name in files:
            shutil.copy2(os.path.join(cur, name), os.path.join(out, name))
            done += os.path.getsize(os.path.join(out, name))
            if job:
                job.check()
                job.update(progress=done / max(1, total), current=name)
        shutil.copystat(cur, out)


def _make_junction(link, target):
    rc, out = winapi.run_hidden(["cmd", "/c", "mklink", "/J", link, target], timeout=60)
    if rc != 0 or not os.path.isdir(link):
        raise OSError(f"mklink failed: {out.strip()}")


def safety(src, dest_root, job=None):
    """Assessment for moving src to dest_root: {"level", "reasons", "info", "drive"}."""
    from . import movesafety
    info = movesafety.inspect(src, job)
    drive = movesafety.drives().get(_drive(dest_root)[:1], {"letter": _drive(dest_root)[:1]})
    level, reasons = movesafety.assess(info, drive)
    return {"level": level, "reasons": reasons, "info": info, "drive": drive}


def _undo_swap(src, old, target):
    """Junction made, old copy still there: put the original back exactly as it was."""
    if is_link_path(src):
        os.rmdir(src)
    os.rename(old, src)
    shutil.rmtree(long_path(target), ignore_errors=True)


def move(job, src, dest_root, link=True, ack=False):
    from . import movesafety
    src = os.path.abspath(src)
    size, files, target = check(src, dest_root, link)
    if _has_links(src):
        raise ValueError("La carpeta contiene enlaces; no se mueve por seguridad / folder contains links")
    if job:
        job.update(message="checking", progress=-1)
    verdict = safety(src, dest_root, job) if link else {"level": "ok", "reasons": [], "info": {}, "drive": {}}
    if verdict["level"] == "block":
        raise ValueError(movesafety.reasons_text(verdict["reasons"]) or "No es seguro mover esta carpeta a ese disco.")
    if verdict["level"] == "danger" and not ack:
        raise ValueError("Confirma que entiendes el riesgo: " + movesafety.reasons_text(verdict["reasons"]))
    smoke = verdict["info"].get("smoke") or []
    before = movesafety.run_smoke(smoke)
    smoke_ok = [c for c, r in zip(smoke, before) if r["ok"]]
    rels = movesafety.sample_files(src) if link else []
    sums = movesafety.digests(src, rels)
    probe = src + ".spacesweep-locktest"
    try:
        os.rename(src, probe)
        os.rename(probe, src)
    except OSError as exc:
        raise ValueError(f"Hay archivos en uso: cierra el programa que usa esta carpeta / files in use ({exc})") from exc
    if job:
        job.update(message="copying", progress=0)
    try:
        _copy_tree(src, target, job, size)
        if fsutil.dir_size(long_path(target))[:2] != (size, files):
            raise OSError("La copia no coincide / copy verification failed")
        if movesafety.digests(target, rels) != sums:
            raise OSError("El contenido copiado no coincide / copied content differs")
    except BaseException:
        shutil.rmtree(long_path(target), ignore_errors=True)
        raise
    old = src + OLD_SUFFIX
    os.rename(src, old)
    if link:
        try:
            _make_junction(src, target)
        except OSError:
            os.rename(old, src)
            shutil.rmtree(long_path(target), ignore_errors=True)
            raise
        if job:
            job.update(message="verifying", progress=-1)
        try:
            through_link = movesafety.digests(src, rels)
        except OSError:
            through_link = None
        after = movesafety.run_smoke(smoke_ok)
        broken = [r["cmd"] for r in after if not r["ok"]]
        if through_link != sums or broken:
            _undo_swap(src, old, target)
            why = ("dejó de funcionar: " + ", ".join(broken)) if broken else "los archivos no se leían bien a través del enlace"
            raise ValueError(f"Se deshizo el movimiento: {why}. La carpeta quedó como estaba en {_drive(src)}.")
    else:
        after = []
    if job:
        job.update(message="cleaning", progress=-1)
    fsutil.delete_contents(long_path(old))
    try:
        os.rmdir(long_path(old))
    except OSError:
        pass
    info, drive = verdict["info"], verdict["drive"]
    _record({"src": src, "target": target, "size": size, "files": files, "time": time.time(), "link": link,
             "app": info.get("app"), "roles": info.get("roles", []), "usb": bool(drive.get("usb")), "level": verdict["level"]})
    return {"src": src, "target": target, "size": size, "files": files, "link": link, "checked": len(rels),
            "smoke": after, "level": verdict["level"], "leftover": os.path.exists(old)}


def restore(job, src):
    """Bring a moved folder back: remove the junction, copy the data home, delete the target copy."""
    src = os.path.abspath(src)
    rec = next((r for r in list_moves() if os.path.normcase(r["src"]) == os.path.normcase(src)), None)
    if not rec:
        raise ValueError("No hay registro de ese movimiento / no record of that move")
    target = rec["target"]
    if not os.path.isdir(target):
        raise ValueError("La copia en el otro disco ya no existe / target copy is missing")
    if os.path.lexists(src) and not is_link_path(src):
        raise ValueError("Ya hay una carpeta normal en la ruta original / a real folder exists at the original path")
    size, files = fsutil.dir_size(long_path(target))
    if shutil.disk_usage(_drive(src) + "\\").free < size + MARGIN:
        raise ValueError("No hay espacio suficiente para traerla de vuelta / not enough space to bring it back")
    if os.path.lexists(src):
        os.rmdir(src)  # removes only the junction
    staging = src + ".spacesweep-restoring"
    try:
        _copy_tree(target, staging, job, size)
        if fsutil.dir_size(long_path(staging))[:2] != (size, files):
            raise OSError("La copia no coincide / copy verification failed")
        os.rename(staging, src)
    except BaseException:
        shutil.rmtree(long_path(staging), ignore_errors=True)
        if rec.get("link", True) and not os.path.lexists(src):
            _make_junction(src, target)  # put things back as they were
        raise
    fsutil.delete_contents(long_path(target))
    try:
        os.rmdir(long_path(target))
    except OSError:
        pass
    data = [r for r in fsutil.load_json(RECORDS, []) if os.path.normcase(r["src"]) != os.path.normcase(src)]
    fsutil.save_json(RECORDS, data)
    return {"src": src, "size": size}


def _record(rec):
    data = [r for r in fsutil.load_json(RECORDS, []) if os.path.normcase(r["src"]) != os.path.normcase(rec["src"])]
    data.append(rec)
    fsutil.save_json(RECORDS, data)


def list_moves():
    out = []
    for r in fsutil.load_json(RECORDS, []):
        r = dict(r)
        r.setdefault("link", True)
        r["linked"] = is_link_path(r["src"]) and os.path.isdir(r["src"])
        r["target_ok"] = os.path.isdir(r["target"])
        out.append(r)
    return out


def suggestions():
    """Big folders that are classic candidates for living on another drive."""
    home = os.path.expanduser("~")
    cands = [
        (os.path.join(home, ".lmstudio", "models"), "ai"), (os.path.join(home, ".ollama", "models"), "ai"),
        (os.path.join(home, ".cache", "huggingface"), "ai"), (os.path.join(home, ".lmstudio", "extensions"), "ai"),
        (os.path.join(home, ".gradle"), "dev"), (os.path.join(home, ".m2"), "dev"), (os.path.join(home, ".cargo"), "dev"),
        (os.path.join(home, ".rustup"), "dev"), (os.path.join(home, ".nuget", "packages"), "dev"),
        (os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk"), "dev"),
    ]
    from . import movesafety
    moved = {os.path.normcase(r["src"]) for r in fsutil.load_json(RECORDS, [])}
    out = []

    def add(path, kind, instead_of=None, min_size=500 * 1024 * 1024):
        if not os.path.isdir(path) or is_link_path(path) or os.path.normcase(path) in moved:
            return 0
        size = fsutil.dir_size(path)[0]
        if size < min_size:
            return 0
        info = movesafety.quick(path)
        out.append({"path": path, "kind": kind, "size": size, "instead_of": instead_of, "app": info.get("app"),
                    "roles": info.get("roles", []), "hot": info.get("hot"), "on_path": bool(info.get("on_path")),
                    "config": info.get("config", []), "smoke": bool(info.get("smoke"))})
        return size

    for path, kind in cands:
        prof = movesafety.profile_for(path)
        subs = [os.path.join(path, s) for s in (prof or {}).get("safer", [])]
        # A tool folder (programs on PATH, settings) is better split: move its cache, keep the rest on C:.
        if subs and sum(add(s, kind, instead_of=path, min_size=300 * 1024 * 1024) for s in subs):
            continue
        add(path, kind)
    out.sort(key=lambda x: -x["size"])
    return out
