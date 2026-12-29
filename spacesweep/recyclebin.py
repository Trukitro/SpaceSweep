"""Smart Recycle Bin: empty only what has been there longer than N days.

Each deleted item is a pair in $Recycle.Bin\\<your SID>: $Ixxxx (metadata: original
path, size, deletion time) and $Rxxxx (the content, file or folder). Windows'
own 'Empty Recycle Bin' is all-or-nothing; reading the $I files lets us keep
recent deletions (the ones you may still want back).
"""

import os
import struct
import time

from . import fsutil, winapi

FILETIME_EPOCH = 11644473600  # seconds between 1601-01-01 and 1970-01-01


def parse_info(data):
    """$I file -> (original_path, size, deleted_unix_time) or None. Supports format v1 (Vista-8) and v2 (10+)."""
    if len(data) < 24:
        return None
    version, size, ft = struct.unpack_from("<qqq", data, 0)
    deleted = ft / 10_000_000 - FILETIME_EPOCH
    if version == 2 and len(data) >= 28:
        (n,) = struct.unpack_from("<i", data, 24)
        path = data[28:28 + n * 2].decode("utf-16-le", "replace").rstrip("\0")
    elif version == 1:
        path = data[24:24 + 520].decode("utf-16-le", "replace").split("\0", 1)[0]
    else:
        return None
    return path, size, deleted


def _bins():
    """$Recycle.Bin folders we can read (our own SID folder on every fixed drive)."""
    out = []
    for d in winapi.list_drives():
        if d["type"] not in ("fixed", "removable"):
            continue
        root = os.path.join(d["root"], "$Recycle.Bin")
        try:
            subs = [e.path for e in os.scandir(root) if e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        for s in subs:
            try:
                os.listdir(s)
                out.append(s)
            except OSError:
                continue  # other users' bins are not readable, as intended
    return out


def items(bins=None):
    now = time.time()
    out = []
    for b in bins if bins is not None else _bins():
        try:
            entries = os.listdir(b)
        except OSError:
            continue
        for name in entries:
            if not name.startswith("$I"):
                continue
            ipath = os.path.join(b, name)
            rpath = os.path.join(b, "$R" + name[2:])
            try:
                with open(ipath, "rb") as fh:
                    meta = parse_info(fh.read())
            except OSError:
                continue
            if not meta or not os.path.lexists(rpath):
                continue
            original, size, deleted = meta
            if os.path.isdir(rpath):
                size = fsutil.dir_size(rpath)[0]
            out.append({"name": os.path.basename(original) or original, "original": original, "size": size,
                        "deleted": deleted, "age_days": int((now - deleted) // 86400), "drive": original[:2].upper(),
                        "info": ipath, "data": rpath})
    out.sort(key=lambda i: i["deleted"])
    return out


def _key(path):
    return os.path.normcase(os.path.realpath(path))


def locate(paths, since, until, bins=None):
    """{key: (info_path, data_path)} for the given original paths, deleted between since and until."""
    wanted, out = {_key(p) for p in paths}, {}
    for b in bins if bins is not None else _bins():
        try:
            names = [n for n in os.listdir(b) if n.startswith("$I")]
        except OSError:
            continue
        for name in names:
            ipath, rpath = os.path.join(b, name), os.path.join(b, "$R" + name[2:])
            try:
                with open(ipath, "rb") as fh:
                    meta = parse_info(fh.read())
            except OSError:
                continue
            if not meta or not since - 5 <= meta[2] <= until + 5 or not os.path.lexists(rpath):
                continue
            key = _key(meta[0])
            if key in wanted:
                out[key] = (ipath, rpath)
    return out


def put_back(paths, since, until, bins=None, job=None):
    """Return deleted items to where they were. Never overwrites what is there now."""
    found = locate(paths, since, until, bins)
    restored, errors = 0, []
    for i, p in enumerate(paths, 1):
        hit = found.get(_key(p))
        name = os.path.basename(p)
        if job:
            job.check()
            job.update(current=p, progress=i / len(paths))
        if not hit:
            errors.append(f"{name}: ya no está en la Papelera / no longer in the Recycle Bin")
            continue
        if os.path.lexists(p):
            errors.append(f"{name}: ya hay otro con ese nombre en su sitio / something with that name is already there")
            continue
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            os.rename(fsutil.long_path(hit[1]), fsutil.long_path(p))
            restored += 1
        except OSError as exc:
            errors.append(f"{name}: {exc}")
            continue
        try:
            os.remove(hit[0])
        except OSError:
            pass  # an orphan $I is harmless: Windows ignores it
    return {"restored": restored, "errors": errors}


def summary(bins=None):
    its = items(bins)
    buckets = {}
    for limit in (7, 30, 90, 365):
        old = [i for i in its if i["age_days"] >= limit]
        buckets[str(limit)] = {"count": len(old), "size": sum(i["size"] for i in old)}
    return {"count": len(its), "size": sum(i["size"] for i in its), "older_than": buckets, "items": its[-300:][::-1]}


def empty_older_than(days, bins=None, job=None):
    """Permanently delete Recycle Bin items deleted more than `days` days ago."""
    from . import activity
    freed = removed = failed = 0
    trail = activity.Trail()
    try:
        for i in items(bins):
            if i["age_days"] < days:
                continue
            try:
                if os.path.isdir(i["data"]) and not fsutil.is_link_path(i["data"]):
                    fsutil.delete_contents(fsutil.long_path(i["data"]))
                    os.rmdir(fsutil.long_path(i["data"]))
                else:
                    os.remove(fsutil.long_path(i["data"]))
                os.remove(i["info"])
                freed += i["size"]
                removed += 1
                trail.add(i["original"], i["size"])
            except OSError:
                failed += 1
            if job and (removed + failed) % 50 == 0:
                job.check()
    finally:
        if removed:
            activity.add("bin_empty", size=freed, freed=freed, files=removed, items=trail.items(), days=days, auto=activity.is_auto(job))
    return {"freed": freed, "removed": removed, "failed": failed, "days": days}
