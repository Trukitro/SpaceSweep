"""Simple mode's "move a big folder": one proposal at a time, and only when every check is clean.

Advanced mode explains a risk and lets you decide. Here there is nobody to weigh it, so anything that would need
explaining is left out: old builds, code projects, tools on PATH, folders that a task or shortcut opens, and any disk that is
external, was flagged for repair, dropped out this week or lost writes this month. The folder always keeps its path
through a link, and the original stays until the user frees it. run() repeats the checks: the page can't widen them.
"""

import os

from . import candidates, fsutil, mover, movesafety

SYSTEM = os.environ.get("SystemDrive", "C:") + "\\"
MIN_SIZE = 1024 ** 3
SPARE = 20 * 1024 ** 3         # room that must be left on the other disk
SHOWN, TRIED = 5, 15
INTERNAL = {"SATA", "ATA", "NVME", "RAID", "SAS"}
FINE = {"config", "cold", "recent"}   # remarks that don't change anything for the user
KINDS = ("archive", "ai")
FOLDER = "SpaceSweep"
NOTE = "LEEME - README.txt"
NOTE_TEXT = ("NO BORRES ESTA CARPETA. Aquí están las carpetas que moviste con SpaceSweep. Se abren desde su sitio de siempre,\r\n"
             "pero los archivos están aquí. Para devolverlas, usa «Traer de vuelta» en SpaceSweep.\r\n\r\n"
             "DO NOT DELETE THIS FOLDER. It holds the folders you moved with SpaceSweep. They open from their usual place,\r\n"
             "but the files are here. To return them, use \"Bring back\" in SpaceSweep.\r\n")


def safe_drives(every):
    """Internal NTFS disks with a clean record. A disk whose record couldn't be read doesn't count as clean."""
    return {k: d for k, d in every.items() if k != SYSTEM[0].upper() and (d.get("bus") or "").upper() in INTERNAL and not d.get("usb")
            and (d.get("fs") or "").upper() == "NTFS" and d.get("known") and not (d.get("dirty") or d.get("repair_requests")
                                                                                  or d.get("remounts") or d.get("lost_writes"))}


def _plain(c):
    """Big, untouched, and nothing known opens it by its path."""
    return c["kind"] in KINDS and not c.get("used_by") and c["size"] >= MIN_SIZE


def _place(c, good, job=None):
    """Letter of the disk for this folder, or None when anything at all would need explaining."""
    info = movesafety.inspect(c["path"], job)
    cold = {"roles": ["data"], "hot": False} if c["kind"] == "archive" else {}  # untouched: leave the SSD for what needs speed
    letter = movesafety.best_drive({**info, **cold, "used_days": c["days"], "size": c["size"]}, good, SPARE)
    if not letter or info.get("on_path") or info.get("app"):  # app: a known tool with its own rules
        return None
    reasons = movesafety.assess(info, good[letter])[1]
    return letter if {r["key"] for r in reasons} <= FINE else None


def propose(job, drive_root=None):
    """{"items", "why", "checked"}: up to SHOWN folders, biggest first. why: None, "disk", "refs" or "none"."""
    good = safe_drives(movesafety.drives(job))
    if not good:
        return {"items": [], "why": "disk"}
    res = candidates.find(job, drive_root or SYSTEM)
    if not res["refs_ok"] and res["items"]:
        return {"items": [], "why": "refs"}
    items = []
    for c in [c for c in res["items"] if _plain(c)][:TRIED]:
        letter = _place(c, good, job)
        if letter:
            items.append({"path": c["path"], "kind": c["kind"], "size": c["size"], "files": c["files"], "days": c["days"], "dest": letter})
        if len(items) == SHOWN:
            break
    return {"items": items, "why": None if items else "none"}


def run(job, src):
    """Move one proposed folder. Where to is decided here, with the disks as they are now."""
    key = os.path.normcase(os.path.abspath(src))
    last = candidates.last(max_days=1) or {"items": [], "refs_ok": False}
    c = next((c for c in last["items"] if os.path.normcase(c["path"]) == key and _plain(c)), None)
    if not c or not last.get("refs_ok"):
        raise ValueError("Vuelve a buscar: esta carpeta ya no está en la lista / search again: this folder is no longer listed")
    if pending():
        raise ValueError("Termina primero con la carpeta que ya moviste / finish with the folder you already moved first")
    job.update(message="checking", progress=-1)
    letter = _place(c, safe_drives(movesafety.drives(job)), job)
    if not letter:
        raise ValueError("Ahora mismo no es seguro moverla. No se movió nada / it isn't safe to move right now. Nothing was moved")
    root = os.path.join(letter + ":\\", FOLDER)
    res = mover.move(job, src, root, link=True, only=FINE)
    _leave_note(root)
    return res


def _leave_note(root):
    path = os.path.join(root, NOTE)
    try:
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8-sig", newline="") as fh:
                fh.write(NOTE_TEXT)
    except OSError:
        pass  # the move is done; the note only helps


def pending():
    """Moves whose original is still here: the space isn't free yet."""
    return [{k: m.get(k) for k in ("src", "target", "size", "time", "target_ok", "linked")} for m in mover.list_moves() if m["link"] and m["old_ok"]]
