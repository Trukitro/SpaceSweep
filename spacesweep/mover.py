"""Move a heavy folder to another drive and leave a directory junction behind.

Programs keep using the old path (C:\\Users\\me\\.lmstudio\\models) while the bytes
live on another drive (J:\\SpaceSweep\\...). Junctions need no administrator rights.

Order of operations, so a failure at any step leaves the original untouched:
  1. checks: not protected, not a link, target drive is NTFS and has room
  2. lock test: rename the folder and back (fails if a program has files open)
  3. copy everything to the target, then read every file back from the disk and compare its hash
  4. rename the original to "<name>.spacesweep-old" (instant, same drive)
  5. create the junction; if that fails, rename the original back
  6. keep the original as "<name>.spacesweep-old" until the user frees it (free_original), so a disk
     that fails days later costs nothing. The space is only recovered at that point

Since 1.7 the move is also checked against what the folder holds and where it goes
(movesafety): it is refused on a disk Windows flagged for repair, needs an explicit OK
when the app would break with the dock off, reads a sample of files again through the
link after the swap, and runs the app's own quick check
(``cargo --version``...) before and after. If the app worked before and not after,
everything is put back as it was.
"""

import ctypes
import os
import shutil
import time

from . import bench, fsutil, winapi
from .fsutil import is_link_path, long_path

RECORDS = "moves.json"
OLD_SUFFIX = ".spacesweep-old"
MARGIN = 512 * 1024 * 1024
KEEP_DAYS = 7  # how long we suggest keeping the original; nothing is ever deleted on its own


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
    if os.path.exists(src + OLD_SUFFIX):
        raise ValueError(f"Queda un original de un movimiento anterior: libéralo primero / free the previous original first: {src + OLD_SUFFIX}")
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


def _listing(root):
    """{relative path: (size, mtime_ns)} for every file."""
    base = long_path(root)
    return {os.path.relpath(p, base): (size, int(mtime * 1000)) for p, size, mtime, _ in fsutil.walk_files(base)}


def _verified_copy(src, dst, job, total):
    """Copy src to dst and prove it: every file is read back from the target disk and compared. Returns files checked."""
    before = _listing(src)
    _copy_tree(src, dst, job, total)
    if job:
        job.update(message="verifying", progress=0)
    copied = _listing(dst)
    if {r: v[0] for r, v in copied.items()} != {r: v[0] for r, v in before.items()}:
        raise OSError("La copia no coincide / copy verification failed")
    done = 0

    def tick(n):
        nonlocal done
        done += n
        if job:
            job.update(progress=min(1, done / max(1, total)))

    for rel in before:
        if job:
            job.check()
            job.update(current=rel)
        a = bench.hash_uncached(os.path.join(long_path(src), rel), job)
        if a != bench.hash_uncached(os.path.join(long_path(dst), rel), job, tick):
            raise OSError(f"El contenido copiado no coincide / copied content differs: {rel}")
    if _listing(src) != before:
        raise OSError("La carpeta cambió durante la copia: cierra lo que la use y repite / the folder changed while copying")
    return len(before)


def _delete_tree(path, job=None):
    fsutil.delete_contents(long_path(path), 0, job)
    try:
        os.rmdir(long_path(path))
    except OSError:
        pass
    return not os.path.exists(path)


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


def safety(src, dest_root, job=None, link=True):
    """Assessment for moving src to dest_root: {"level", "reasons", "info", "drive"}."""
    from . import movesafety
    info = movesafety.inspect(src, job)
    every = movesafety.drives()
    drive = every.get(_drive(dest_root)[:1], {"letter": _drive(dest_root)[:1]})
    level, reasons = (movesafety.assess if link else movesafety.assess_archive)(info, drive)
    return {"level": level, "reasons": reasons, "info": info, "drive": drive,
            "best": movesafety.best_drive(info, every), "tier": movesafety.tier(info)}


def _undo_swap(src, old, target):
    """Junction made, old copy still there: put the original back exactly as it was."""
    if is_link_path(src):
        os.rmdir(src)
    os.rename(old, src)
    shutil.rmtree(long_path(target), ignore_errors=True)


def move(job, src, dest_root, link=True, ack=False, extra=None, only=None):
    """only: the remarks (reason keys) accepted without asking; any other stops the move. Simple mode uses it."""
    from . import movesafety
    src = os.path.abspath(src)
    size, files, target = check(src, dest_root, link)
    if _has_links(src):
        raise ValueError("La carpeta contiene enlaces; no se mueve por seguridad / folder contains links")
    if job:
        job.update(message="checking", progress=-1)
    verdict = safety(src, dest_root, job, link)
    if verdict["level"] == "block":
        raise ValueError(movesafety.reasons_text(verdict["reasons"]) or "No es seguro mover esta carpeta a ese disco.")
    if only is not None and not {r["key"] for r in verdict["reasons"]} <= set(only):
        raise ValueError(movesafety.reasons_text(verdict["reasons"]))
    if verdict["level"] == "danger" and not ack:
        raise ValueError("Confirma que entiendes el riesgo: " + movesafety.reasons_text(verdict["reasons"]))
    smoke = (verdict["info"].get("smoke") or []) if link else []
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
        checked = _verified_copy(src, target, job, size)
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
    info, drive = verdict["info"], verdict["drive"]
    _record({"src": src, "target": target, "size": size, "files": files, "time": time.time(), "link": link,
             "app": info.get("app"), "roles": info.get("roles", []), "usb": bool(drive.get("usb")), "level": verdict["level"],
             "old": old, "keep_until": time.time() + KEEP_DAYS * fsutil.DAY, **(extra or {})})
    return {"src": src, "target": target, "size": size, "files": files, "link": link, "checked": checked,
            "smoke": after, "level": verdict["level"], "old": old}


def _regroup(folder, parent):
    """Put archived versions back into their folder. What already exists there is left alone."""
    os.makedirs(parent, exist_ok=True)
    for name in os.listdir(folder):
        if not os.path.lexists(os.path.join(parent, name)):
            os.rename(os.path.join(folder, name), os.path.join(parent, name))
    try:
        os.rmdir(folder)
    except OSError:
        pass
    return not os.path.exists(folder)


def archive_versions(job, parent, names, dest_root):
    """Gather old builds into "<parent> (versiones viejas)" next to it and archive that one folder.

    Gathering is a rename on the same drive. If the move fails they go straight back.
    """
    parent = os.path.abspath(parent)
    names = list(dict.fromkeys(names))
    if not names or any(os.path.basename(n) != n or n in (".", "..") for n in names):
        raise ValueError("Lista de versiones no válida / invalid version list")
    missing = [n for n in names if not os.path.isdir(os.path.join(parent, n)) or is_link_path(os.path.join(parent, n))]
    if missing:
        raise ValueError(f"Ya no está: {missing[0]}. Vuelve a buscar. / no longer there, search again")
    group = parent + " (versiones viejas)"
    if os.path.lexists(group) or os.path.exists(group + OLD_SUFFIX):
        raise ValueError(f"Ya hay versiones archivadas de esta carpeta: libera o trae de vuelta «{os.path.basename(group)}» primero.")
    os.mkdir(group)
    try:
        for n in names:
            os.rename(os.path.join(parent, n), os.path.join(group, n))
        res = move(job, group, dest_root, link=False, extra={"parent": parent, "count": len(names)})
    except BaseException as exc:
        _regroup(group, parent)
        if isinstance(exc, PermissionError):
            raise ValueError(f"Hay archivos en uso en esas versiones / files in use ({exc})") from exc
        raise
    return {**res, "versions": len(names)}


def _find(src):
    rec = next((r for r in list_moves() if os.path.normcase(r["src"]) == os.path.normcase(os.path.abspath(src))), None)
    if not rec:
        raise ValueError("No hay registro de ese movimiento / no record of that move")
    return rec


def _damaged(old, target, job=None):
    """Files the user hasn't changed since the move whose content on the target no longer matches the original."""
    a, b = _listing(old), _listing(target)
    same = [r for r, v in a.items() if b.get(r) == v]
    total, done, bad = sum(a[r][0] for r in same), 0, []

    def tick(n):
        nonlocal done
        done += n
        if job:
            job.update(progress=min(1, done / max(1, total)))

    for rel in same:
        if job:
            job.check()
            job.update(current=rel)
        try:
            ok = bench.hash_uncached(os.path.join(long_path(old), rel), job) == \
                bench.hash_uncached(os.path.join(long_path(target), rel), job, tick)
        except OSError:
            ok = False
        if not ok:
            bad.append(rel)
    return bad


def free_original(job, src):
    """Delete the original kept after a move, once the copy on the other drive is proven readable and intact."""
    rec = _find(src)
    old = rec.get("old")
    if not old or not os.path.isdir(old):
        raise ValueError("Ya no queda original que borrar / no original left")
    if not old.endswith(OLD_SUFFIX) or is_link_path(old):
        raise ValueError("Ruta inesperada; no se borra nada / unexpected path")
    if not rec["target_ok"] or (rec["link"] and not rec["linked"]):
        raise ValueError(f"No se puede leer la copia en {rec['target']}: el original se queda / the copy can't be read")
    if job:
        job.update(message="verifying", progress=0)
    size = fsutil.dir_size(long_path(old))[0]
    if size and not fsutil.dir_size(long_path(rec["target"]))[1]:
        raise ValueError("La copia está vacía: el original se queda / the copy is empty")
    bad = _damaged(old, rec["target"], job)
    if bad:
        raise ValueError(f"{len(bad)} archivos de la copia están dañados ({bad[0]}…): el original se queda. Usa «Traer de vuelta».")
    gone = _delete_tree(old, job)
    if gone:
        _record({k: v for k, v in rec.items() if k not in ("old", "keep_until", "linked", "target_ok", "old_ok", "old_ready")})
    return {"src": rec["src"], "freed": size - (0 if gone else fsutil.dir_size(long_path(old))[0]), "leftover": None if gone else old}


def restore(job, src):
    """Bring a moved folder back; archived versions return to the folder they came from."""
    rec = _find(src)
    res = _restore(job, src)
    if rec.get("parent") and _regroup(res["src"], rec["parent"]):
        res["src"] = rec["parent"]
    return res


def _restore(job, src):
    """Bring a moved folder back: remove the junction, copy the data home, delete the target copy."""
    src = os.path.abspath(src)
    rec = _find(src)
    target, old = rec["target"], rec["old"] if rec["old_ok"] else None
    if os.path.lexists(src) and not is_link_path(src):
        raise ValueError("Ya hay una carpeta normal en la ruta original / a real folder exists at the original path")
    # The original is still here and nothing changed on the copy (or the copy is gone): just put it back.
    if old and (not os.path.isdir(target) or _listing(old) == _listing(target)):
        lost = not os.path.isdir(target)
        if os.path.lexists(src):
            os.rmdir(src)
        os.rename(old, src)
        if not lost:
            _delete_tree(target, job)
        _forget(src)
        return {"src": src, "size": rec["size"], "from_original": True, "copy_missing": lost}
    if not os.path.isdir(target):
        raise ValueError("La copia en el otro disco ya no existe / target copy is missing")
    size, files = fsutil.dir_size(long_path(target))
    if shutil.disk_usage(_drive(src) + "\\").free < size + MARGIN:
        raise ValueError("No hay espacio suficiente para traerla de vuelta / not enough space to bring it back")
    if os.path.lexists(src):
        os.rmdir(src)  # removes only the junction
    staging = src + ".spacesweep-restoring"
    try:
        _verified_copy(target, staging, job, size)
        os.rename(staging, src)
    except BaseException:
        shutil.rmtree(long_path(staging), ignore_errors=True)
        if rec.get("link", True) and not os.path.lexists(src):
            _make_junction(src, target)  # put things back as they were
        raise
    _delete_tree(target, job)
    _forget(src)
    # The copy had newer files, so it won; the first original stays for the user to compare or delete.
    return {"src": src, "size": size, "from_original": False, "old": old}


def _forget(src):
    data = [r for r in fsutil.load_json(RECORDS, []) if os.path.normcase(r["src"]) != os.path.normcase(src)]
    fsutil.save_json(RECORDS, data)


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
        r["old_ok"] = bool(r.get("old")) and os.path.isdir(r["old"])
        r["old_ready"] = r["old_ok"] and time.time() >= r.get("keep_until", 0)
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
