"""What SpaceSweep did on this PC, and how to undo it.

One JSON object per line in activity.jsonl. Lines are only ever added (an undo adds a line too), so the app and the
scheduled tasks can both write, and a crash can't damage what was already there.

Writing the log never stops the work it describes: if the disk is full, cleaning it matters more.
"""

import heapq
import json
import os
import threading
import time
import uuid

from . import fsutil

FILE = "activity.jsonl"
KEEP = 2000              # entries kept when the file is trimmed
MAX_BYTES = 30 * 1024 * 1024
SHOWN = 300              # files listed per entry for things that can't be undone
_lock = threading.Lock()


class Trail:
    """Counts every deleted file and remembers the biggest ones. Survives a cancelled job."""

    def __init__(self, cap=SHOWN):
        self.cap, self.freed, self.deleted, self._heap = cap, 0, 0, []

    def add(self, path, size):
        self.freed += size
        self.deleted += 1
        path = path[4:] if path.startswith("\\\\?\\") else path
        item = (size, path.replace(".spacesweep-del", ""))
        if len(self._heap) < self.cap:
            heapq.heappush(self._heap, item)
        else:
            heapq.heappushpop(self._heap, item)

    def items(self):
        return [[p, s] for s, p in sorted(self._heap, reverse=True)]


def _path():
    return os.path.join(fsutil.app_data_dir(), FILE)


def _trim(path):
    try:
        if os.path.getsize(path) <= MAX_BYTES:
            return
        with open(path, encoding="utf-8") as fh:
            last = fh.readlines()[-KEEP:]
        while len(last) > 1 and sum(map(len, last)) > MAX_BYTES // 2:
            last = last[len(last) // 4 or 1:]
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            fh.writelines(last)
        os.replace(path + ".tmp", path)
    except (OSError, ValueError):
        pass  # no log yet, or another program has it open: trim it next time, and still write the new line


def _append(obj):
    try:
        with _lock:
            path = _path()
            _trim(path)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
        return True
    except (OSError, ValueError):
        return False


def is_auto(job):
    """Scheduled runs name their jobs auto-…"""
    return bool(job) and job.kind.startswith("auto")


def add(kind, subject="", size=0, freed=0, files=0, items=(), undo=None, status="done", note=None, auto=False, **extra):
    """Record one action and return its id. items: [[path, bytes]]. undo: {"type": ..., ...} or None."""
    items = list(items)
    entry = {"id": uuid.uuid4().hex[:12], "time": time.time(), "kind": kind, "subject": subject, "size": size, "freed": freed,
             "files": files or len(items), "items": items, "undo": undo, "status": status, "note": note, "auto": bool(auto), **extra}
    _append(entry)
    return entry["id"]


def _read():
    out, undone = {}, {}
    try:
        with open(_path(), encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue  # a line cut short by a power loss
                if not isinstance(e, dict):
                    continue
                if e.get("undo_of"):
                    undone[e["undo_of"]] = e
                elif e.get("id"):
                    out[e["id"]] = e
    except OSError:
        pass
    for i, u in undone.items():
        if i in out:
            out[i]["undone"] = {"time": u["time"], "ok": u.get("ok", 0), "failed": u.get("failed", 0)}
    return out


def _can_undo(e, moves):
    u = e.get("undo")
    if not u or (e.get("undone") and not e["undone"]["failed"]):
        return False
    if u["type"] == "move":
        return os.path.normcase(u["src"]) in moves
    if u["type"] == "organize":
        return os.path.isfile(os.path.join(fsutil.app_data_dir(), "undo", os.path.basename(u["name"])))
    if u["type"] == "compress":
        return os.path.isdir(u["path"])
    if u["type"] == "recycle":
        return u.get("found", 1) > 0
    return True


def recent(limit=300):
    """Newest first, without the file lists (detail() has them)."""
    from . import mover
    moves = {os.path.normcase(m["src"]) for m in mover.list_moves()}
    every = sorted(reversed(_read().values()), key=lambda e: -e["time"])  # same instant: the last one written goes first
    out = []
    for e in every[:limit]:
        out.append({**{k: v for k, v in e.items() if k not in ("items", "undo")}, "listed": len(e.get("items") or []),
                    "can_undo": _can_undo(e, moves), "undo_type": (e.get("undo") or {}).get("type")})
    return {"entries": out, "count": len(every), "freed": sum(e.get("freed") or 0 for e in every),
            "since": every[-1]["time"] if every else None}


def detail(entry_id):
    e = _read().get(entry_id)
    if not e:
        raise ValueError("Ya no está en el registro / no longer in the log")
    return {"items": e.get("items") or [], "files": e.get("files", 0), "parts": e.get("parts") or []}


def undo(job, entry_id):
    """Reverse one action. Returns {"ok", "failed", "errors"}; what couldn't be reversed stays as it is."""
    from . import mover
    e = _read().get(entry_id)
    if not e or not _can_undo(e, {os.path.normcase(m["src"]) for m in mover.list_moves()}):
        raise ValueError("Esto ya no se puede deshacer / this can no longer be undone")
    u, errors, ok = e["undo"], [], 0
    if u["type"] == "recycle":
        from . import recyclebin
        res = recyclebin.put_back([i[0] for i in e["items"]], u["since"], u["until"], job=job)
        ok, errors = res["restored"], res["errors"]
    elif u["type"] == "move":
        mover.restore(job, u["src"])
        ok = 1
    elif u["type"] == "organize":
        from . import organizer
        res = organizer.undo(job, u["name"])
        ok, errors = res["restored"], [f"{f['path']}: {f['error']}" for f in res["failed"]]
    elif u["type"] == "compress":
        from . import compress
        if compress.decompress(job, u["path"])["returncode"] != 0:
            raise RuntimeError("Windows no pudo descomprimirla del todo / Windows couldn't fully decompress it")
        ok = 1
    elif u["type"] in ("startup", "disk_on"):
        if u["type"] == "startup":
            from . import startup
            res = startup.set_enabled(u["entry"], u["ref"], u["enabled"], u["delayed"])
        else:
            from . import diskguard
            res = diskguard.enable(u["instance"], job=job)
        if not res["ok"]:
            raise RuntimeError(res.get("error") or "Windows no lo permitió / Windows refused")
        ok = 1
    else:
        raise ValueError(u["type"])
    if ok:
        _append({"undo_of": entry_id, "time": time.time(), "ok": ok, "failed": len(errors)})
    return {"ok": ok, "failed": len(errors), "errors": errors[:20]}


def log_deleted(results, permanent, started, auto=False):
    """Record a fsutil.delete_paths run. For the Recycle Bin, count what is really there to be brought back:
    Windows deletes for good what doesn't fit in the bin, and drives without one."""
    good = [r for r in results if r["ok"]]
    if not good:
        return None
    size = sum(r["size"] for r in good)
    items = [[r["path"], r["size"]] for r in good]
    subject = os.path.dirname(good[0]["path"]) if len({os.path.dirname(r["path"]) for r in good}) == 1 and len(good) > 1 else good[0]["path"]
    if permanent:
        items.sort(key=lambda i: -i[1])
        return add("delete", subject, size=size, freed=size, files=len(good), items=items[:SHOWN], auto=auto)
    from . import recyclebin
    until = time.time()
    found = len(recyclebin.locate([i[0] for i in items], started, until))
    return add("recycle", subject, size=size, items=items, auto=auto, missing=len(good) - found,
               undo={"type": "recycle", "since": started, "until": until, "found": found})
