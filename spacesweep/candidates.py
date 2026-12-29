"""Which big folders can leave the system drive, and where should each one go?

One walk over your own folders (never Windows, Program Files, ProgramData or AppData), then a
classification of every folder of 500 MB or more:

  versions  a folder of numbered builds (v1.0, v1.1...): keep the last few, archive the rest
  ai        AI models: an internal SSD, because they are read whole when loaded
  archive   nobody has touched it for 30 days: an archive disk
  project   a whole code project idle for 90 days

What is in use is not suggested, only counted. Inside an active project only folders holding a few
big files qualify (ROMs, videos), never source code, and with git only what git ignores.
Nothing here moves anything: mover does, after its own checks.
"""

import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

from . import devprojects, fsutil, movesafety, winapi

DAY = 86400
PROGRAM_EXES = 3               # from here on a folder counts as holding a program
MIN_SIZE = 500 * 1024 * 1024
BIG_FILE = 5 * 1024 * 1024     # average size that tells media/ROMs from source code
COLD_DAYS, PROJECT_DAYS = movesafety.COLD_DAYS, 90
KEEP_VERSIONS, MIN_VERSIONS = 3, 5
STORE = "candidates.json"

SYSTEM_TOP = {"windows", "program files", "program files (x86)", "programdata", "users", "recovery", "boot", "perflogs", "msocache",
              "system volume information", "documents and settings", "inetpub", "xboxgames", "windowsapps", "config.msi", "intel",
              "wsl2-distros", "temp", "tmp"}
# Settings, saves and tool data that programs expect to find right here.
HOME_SKIP = {"appdata", "saved games", "my games", "onedrive", "dropbox", "google drive", "iclouddrive", "ntuser"}
BUILD = {"node_modules", "build", "dist", "target", "bin", "obj", "venv", "env", "__pycache__", "site-packages"}
CLOUD = 0x1000 | 0x40000 | 0x400000   # offline / recall on open / recall on data access: moving would download it
VERSION = re.compile(r"^(?:.*[ _-])?v?\d+(?:\.\d+)+(?:[ ._-]?\w+)*$", re.I)


class Dir:
    __slots__ = ("path", "name", "size", "files", "newest", "exes", "models", "names", "kids", "cloud", "links", "denied")

    def __init__(self, path):
        self.path, self.name = path, os.path.basename(path)
        self.size = self.files = self.exes = self.models = 0
        self.newest = 0.0
        self.names, self.kids = set(), []
        self.cloud = self.links = self.denied = False


def _list(d, count):
    """Read one folder into d and return its sub-folders."""
    try:
        it = os.scandir(d.path)
    except OSError:
        d.denied = True
        return []
    with it:
        for e in it:
            low = e.name.lower()
            try:
                st = e.stat(follow_symlinks=False)
                if fsutil.is_link_entry(e):
                    d.links = True
                    continue
                if e.is_dir(follow_symlinks=False):
                    d.names.add(low)
                    if low in HOME_SKIP:
                        d.links = True  # holds something that must stay: never move it whole
                        continue
                    d.kids.append(Dir(e.path))
                    continue
            except OSError:
                d.denied = True
                continue
            ext = os.path.splitext(low)[1]
            if low in devprojects.MARKERS or ext in devprojects.MARKER_EXT:
                d.names.add(low)
            d.size += st.st_size
            d.files += 1
            d.newest = max(d.newest, st.st_mtime, st.st_ctime)  # a file copied here yesterday isn't old
            d.exes += ext in (".exe", ".dll")
            d.models += ext in movesafety.AI_EXT and st.st_size >= movesafety.AI_MIN
            d.cloud = d.cloud or bool(getattr(st, "st_file_attributes", 0) & CLOUD)
            count[0] += 1
    return d.kids


def walk(root, job=None, count=None, workers=8):
    """Tree of Dir with totals. Links are never followed; a folder holding one can't be moved, so it is marked."""
    top = Dir(root)
    order, queue = [top], [top]
    count = count if count is not None else [0]
    while queue and len(queue) < 200:  # breadth first until there is enough to share out
        d = queue.pop(0)
        kids = _list(d, count)
        order += kids
        queue += kids
        if job:
            job.check()

    def branch(d):
        mine, stack = [], [d]
        while stack:
            if job:
                job.check()
            cur = stack.pop()
            kids = _list(cur, count)
            mine += kids
            stack += kids
            if job and len(mine) % 50 == 0:
                job.update(current=cur.path, count=count[0])
        return mine

    with ThreadPoolExecutor(max_workers=workers) as pool:  # scandir waits on the disk, so threads do help
        for mine in pool.map(branch, queue):
            order += mine
    for d in reversed(order):
        for k in d.kids:
            d.size += k.size
            d.files += k.files
            d.newest = max(d.newest, k.newest)
            d.exes += k.exes
            d.models += k.models
            d.cloud, d.links, d.denied = d.cloud or k.cloud, d.links or k.links, d.denied or k.denied
    return top


# Who starts something by its full path: scheduled tasks, services, sign-in entries and shortcuts.
REFS_PS = r"""
$ErrorActionPreference='SilentlyContinue'
$out=New-Object System.Collections.ArrayList
Get-ScheduledTask | Where-Object {$_.TaskPath -notlike '\Microsoft\*'} | ForEach-Object { $t=$_; foreach($a in $t.Actions){ [void]$out.Add([pscustomobject]@{name=$t.TaskName;text="$($a.Execute) $($a.Arguments) $($a.WorkingDirectory)"}) } }
Get-CimInstance Win32_Service | ForEach-Object { [void]$out.Add([pscustomobject]@{name=$_.DisplayName;text="$($_.PathName)"}) }
foreach($k in 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run','HKLM:\Software\Microsoft\Windows\CurrentVersion\Run'){ $i=Get-Item $k; foreach($n in $i.Property){ [void]$out.Add([pscustomobject]@{name=$n;text="$($i.GetValue($n))"}) } }
$sh=New-Object -ComObject WScript.Shell
$dirs=[Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('StartMenu'),[Environment]::GetFolderPath('CommonStartMenu'),[Environment]::GetFolderPath('CommonDesktopDirectory'),"$env:APPDATA\Microsoft\Internet Explorer\Quick Launch"
Get-ChildItem $dirs -Recurse -Filter *.lnk | ForEach-Object { $l=$sh.CreateShortcut($_.FullName); [void]$out.Add([pscustomobject]@{name=$_.BaseName;text="$($l.TargetPath) $($l.Arguments) $($l.WorkingDirectory)"}) }
ConvertTo-Json -Compress -InputObject @($out)
"""


def references():
    """[{name, text}], or None when Windows didn't answer."""
    from . import usbdisks
    return usbdisks._ps(REFS_PS, 60)


def used_by(path, refs):
    """Names of the tasks, services and shortcuts that point inside path."""
    key = os.path.expandvars(path).lower().rstrip("\\/").replace("/", "\\")
    pat = re.compile(re.escape(key) + r"(?=[\\\"' ]|$)")
    return sorted({r.get("name") or "?" for r in refs or [] if pat.search(os.path.expandvars(r.get("text") or "").lower().replace("/", "\\"))})


def is_project(d):
    return bool(d.names & set(devprojects.MARKERS)) or any(os.path.splitext(n)[1] in devprojects.MARKER_EXT for n in d.names)


def version_key(name):
    return [int(x) for x in re.findall(r"\d+", name)[:6]]


def old_versions(d, keep=KEEP_VERSIONS):
    """Sub-folders that are old builds, oldest first; [] unless almost everything in d is a numbered version."""
    vers = [k for k in d.kids if VERSION.match(k.name)]
    if len(vers) < MIN_VERSIONS or len(vers) < 0.8 * len(d.kids):
        return []
    vers.sort(key=lambda k: version_key(k.name))
    return vers[:-keep]


def _git_ignored(path):
    """True only when git confirms the folder isn't part of the repository."""
    rc, _ = winapi.run_hidden(["git", "-C", os.path.dirname(path), "check-ignore", "-q", path], timeout=20)
    return rc == 0


def _in_use_by_path(path):
    """Something finds this folder by its path: a PATH entry inside it."""
    return any(movesafety._under(e, path) for e in movesafety._path_entries())


def classify(top, fixed=(), now=None, min_size=MIN_SIZE, ignored=_git_ignored, personal=()):
    """[candidate] for one tree. `fixed`: folders that never move themselves (Documents, Downloads, the profile).

    `personal`: folders where you keep things (Documents, Downloads...). Outside them a folder with programs is taken
    as an installed app and never suggested: running a program leaves no date behind, so it can look abandoned.
    """
    now = now or time.time()
    fixed = {os.path.normcase(os.path.abspath(p)) for p in fixed if p}
    out = []

    def add(d, kind, **kw):
        out.append({"path": d.path, "kind": kind, "size": d.size, "files": d.files, "exes": d.exes, "models": d.models,
                    "days": max(0, int((now - d.newest) // DAY)), **kw})

    def visit(d, project, git):
        if d.size < min_size:
            return
        root = os.path.normcase(d.path) in fixed
        if not root and (d.name.startswith((".", "$")) or d.name.endswith((".spacesweep-old", ".spacesweep-del"))
                         or (project and d.name.lower() in BUILD)):
            return
        days = (now - d.newest) / DAY
        movable = not (root or d.cloud or d.links or d.denied)
        if movable and d.exes and (_in_use_by_path(d.path) or (
                d.exes >= PROGRAM_EXES and not any(movesafety._under(d.path, p) for p in personal if p))):
            return
        here = not root and is_project(d)
        if here and movable and days >= PROJECT_DAYS and not git:
            return add(d, "project")
        inside_git = git or (here and ".git" in d.names)
        inside = project or here
        if movable and not here:
            old = old_versions(d)
            old_size = sum(k.size for k in old)
            if old and old_size >= min_size and (not inside_git or ignored(d.path)):
                o = Dir(d.path)
                o.size, o.files, o.newest = old_size, sum(k.files for k in old), max(k.newest for k in old)
                return add(o, "versions", names=[k.name for k in old], keep=[k.name for k in d.kids if k not in old])
            big = d.size / max(1, d.files) >= BIG_FILE
            if (d.models or days >= COLD_DAYS) and (not inside or big) and (not inside_git or ignored(d.path)):
                return add(d, "ai" if d.models and big else "archive")
        for k in d.kids:
            visit(k, inside, inside_git)

    visit(top, False, False)
    return out


def destination(c, drives):
    """(letter or None, link). Data keeps its path through a link; old builds, idle projects and programs are just put away,
    so a dock that is off can't break anything. What a task or shortcut opens keeps its path and stays on an internal disk."""
    refs = bool(c.get("used_by")) and c["kind"] != "versions"
    info = {"src": c["path"], "size": c["size"], "roles": ["runtime"] if refs else ["data"], "models": c["models"] if c["kind"] == "ai" else 0,
            "used_days": c["days"] if c["kind"] == "ai" else max(c["days"], COLD_DAYS)}
    return movesafety.best_drive(info, drives), refs or c["kind"] in ("ai", "archive") and c["exes"] < PROGRAM_EXES


def roots(drive_root):
    """Folders to look into: your profile, plus top-level folders of the drive that aren't Windows' own."""
    home = os.path.expanduser("~")
    out = [home] if os.path.splitdrive(home)[0].upper() == os.path.splitdrive(drive_root)[0].upper() else []
    try:
        for e in os.scandir(drive_root):
            if e.is_dir(follow_symlinks=False) and not fsutil.is_link_entry(e) and e.name.lower() not in SYSTEM_TOP \
                    and not e.name.startswith(("$", "found.")):
                out.append(e.path)
    except OSError:
        pass
    return out


def find(job, drive_root="C:\\", min_size=MIN_SIZE):
    started = time.time()
    folders = [p for p in winapi.user_folders().values() if p]
    home = os.path.expanduser("~")
    drives = movesafety.drives()
    items, seen, count = [], 0, [0]
    todo = roots(drive_root)
    for i, r in enumerate(todo):
        job.update(message="candidates", current=r, progress=i / max(1, len(todo)))
        top = walk(r, job, count)
        seen += top.size
        items += classify(top, folders + [home], min_size=min_size, personal=folders)
    items.sort(key=lambda c: -c["size"])
    job.update(current="Tareas y accesos directos", progress=-1)
    refs = references() if items else []
    for c in items:
        c["used_by"] = used_by(c["path"], refs)
        c["dest"], c["link"] = destination(c, drives)
        if c["dest"]:
            c["dest_lost"] = drives[c["dest"]].get("lost_writes", 0)
            drives[c["dest"]] = dict(drives[c["dest"]], free=drives[c["dest"]]["free"] - c["size"])  # room left for the next one
    res = {"time": time.time(), "drive": drive_root, "items": items, "total": sum(c["size"] for c in items), "seen": seen, "refs_ok": refs is not None,
           "files": count[0], "seconds": round(time.time() - started, 1)}
    fsutil.save_json(STORE, res)
    return res


def last(drive_root=None, max_days=7):
    """The last search, without what has been moved or deleted since. None if there is none or it is old."""
    res = fsutil.load_json(STORE, None)
    if not res or time.time() - res.get("time", 0) > max_days * DAY or (drive_root and res["drive"][:1].upper() != drive_root[:1].upper()):
        return None
    res["items"] = [c for c in res["items"] if os.path.isdir(c["path"]) and not fsutil.is_link_path(c["path"])
                    and (c["kind"] != "versions" or all(os.path.isdir(os.path.join(c["path"], n)) for n in c["names"]))]
    res["total"] = sum(c["size"] for c in res["items"])
    return res
