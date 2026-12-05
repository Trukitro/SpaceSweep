"""Fast copy to a USB dock disk.

Measured on a Sabrent DS-4SSD (JMicron bridge without UASP): the bays share one channel, so two copies to
two dock disks at once are no faster than one, and a 2.5" HDD tops out near 90-115 MB/s. What does help:
  * one copy at a time (shares the dock lock with Dock Lab's tests and the transfer monitor);
  * big files one after another through Windows' own copy engine without the cache (COPY_FILE_NO_BUFFERING),
    which streams large sequential writes instead of filling RAM and flushing in bursts;
  * small files with a few parallel workers, or packed into one uncompressed .zip so the HDD writes a single
    sequential stream instead of thousands of tiny files with their metadata.

Nothing is ever overwritten or deleted on either side. Each file is written as "<name>.sscopy-part" and renamed
when complete, so an interrupted copy leaves no file that looks finished; running the same copy again skips the
files that are already there (same size and date) and resumes the rest.
"""

import ctypes
import os
import shutil
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

from . import fsutil, winapi
from .fsutil import long_path

BIG = 8 * 1024 * 1024          # files from this size are copied unbuffered, one at a time
PART = ".sscopy-part"
MARGIN = 256 * 1024 * 1024
HISTORY = "fastcopy.json"
COPY_FILE_FAIL_IF_EXISTS = 0x1
COPY_FILE_NO_BUFFERING = 0x1000
PROGRESS_CONTINUE, PROGRESS_CANCEL = 0, 1

if winapi.IS_WINDOWS:
    _k = ctypes.WinDLL("kernel32", use_last_error=True)
    PROGRESS = ctypes.WINFUNCTYPE(ctypes.c_uint, ctypes.c_longlong, ctypes.c_longlong, ctypes.c_longlong,
                                  ctypes.c_longlong, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p,
                                  ctypes.c_void_p, ctypes.c_void_p)
    _k.CopyFileExW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, PROGRESS, ctypes.c_void_p,
                               ctypes.POINTER(ctypes.c_int), ctypes.c_uint]
    _k.CopyFileExW.restype = ctypes.c_int
    _k.SetThreadExecutionState.argtypes = [ctypes.c_uint]
    _k.SetThreadExecutionState.restype = ctypes.c_uint


class Stats:
    """Bytes done, current speed over the last few seconds, average and peak. Thread-safe."""

    def __init__(self, total):
        self.total = total
        self.done = 0
        self.files = 0
        self.started = time.monotonic()
        self.samples = [(self.started, 0)]
        self.peak = 0.0
        self.lock = threading.Lock()

    def add(self, n, file_done=False):
        with self.lock:
            self.done += n
            if file_done:
                self.files += 1
            now = time.monotonic()
            if now - self.samples[-1][0] >= 0.5:
                self.samples.append((now, self.done))
                self.samples = [s for s in self.samples if now - s[0] <= 5] or self.samples[-1:]
                if len(self.samples) > 1 and now - self.samples[0][0] >= 2:
                    self.peak = max(self.peak, self.rate())

    def rate(self):
        t0, b0 = self.samples[0]
        t1, b1 = self.samples[-1]
        return (b1 - b0) / 1e6 / (t1 - t0) if t1 > t0 else 0.0

    def average(self):
        el = time.monotonic() - self.started
        return self.done / 1e6 / el if el > 0 else 0.0


def _same(dst, size, mtime):
    try:
        st = os.stat(long_path(dst))
    except OSError:
        return None  # missing
    return st.st_size == size and abs(st.st_mtime - mtime) <= 2


def _inside(child, parent):
    child, parent = os.path.normcase(os.path.abspath(child)), os.path.normcase(os.path.abspath(parent))
    return child == parent or child.startswith(parent.rstrip("\\/") + os.sep)


def plan(sources, dest, job=None):
    """What would be copied: files to copy, already there, and conflicts (same name, different file)."""
    dest = os.path.abspath(dest)
    if not sources:
        raise ValueError("Elige al menos un archivo o carpeta / pick at least one file or folder")
    if not os.path.isdir(dest):
        raise ValueError("La carpeta destino no existe / destination folder not found")
    items, skipped, conflicts = [], 0, []
    skipped_bytes = 0
    for src in sources:
        src = os.path.abspath(src)
        if not os.path.exists(src):
            raise ValueError(f"No existe / not found: {src}")
        if _inside(dest, src):
            raise ValueError("El destino está dentro del origen / destination is inside the source")
        base = os.path.basename(src.rstrip("\\/")) or src[0]
        if os.path.isfile(src):
            st = os.stat(src)
            entries = [(src, base, st.st_size, st.st_mtime)]
        else:
            root = long_path(src)
            entries = [(p, os.path.join(base, os.path.relpath(p, root)), size, mtime)
                       for p, size, mtime, _ in fsutil.walk_files(root, job)]
        for p, rel, size, mtime in entries:
            if rel.endswith(PART):
                continue
            target = os.path.join(dest, rel)
            same = _same(target, size, mtime)
            if same:
                skipped += 1
                skipped_bytes += size
            elif same is False:
                if len(conflicts) < 200:
                    conflicts.append(target)
                else:
                    conflicts.append(None)
            else:
                items.append({"src": p, "rel": rel, "size": size, "mtime": mtime})
    big = [i for i in items if i["size"] >= BIG]
    small = [i for i in items if i["size"] < BIG]
    total = sum(i["size"] for i in items)
    free = shutil.disk_usage(os.path.splitdrive(dest)[0] + "\\").free
    return {"dest": dest, "items": items, "files": len(items), "bytes": total,
            "big_files": len(big), "big_bytes": sum(i["size"] for i in big),
            "small_files": len(small), "small_bytes": sum(i["size"] for i in small),
            "skipped": skipped, "skipped_bytes": skipped_bytes,
            "conflicts": len(conflicts), "conflict_examples": [c for c in conflicts if c][:20],
            "free": free, "fits": free >= total + MARGIN,
            "measured_write": measured_write(dest)}


def measured_write(path):
    """Last Dock Lab write speed for this drive, in MB/s (what the disk really sustains), or None."""
    from . import dockdiag
    root = os.path.splitdrive(os.path.abspath(path))[0].upper() + "\\"
    for b in reversed(dockdiag.history().get("benchmarks", [])):
        if not b.get("write") or b.get("together"):
            continue
        for r in b.get("results", []):
            mbs = ((r.get("phases") or {}).get("write") or {}).get("mbs")
            if r.get("root", "").upper() == root and mbs:
                return mbs
    return None


def _copy_one(src, dst, flags, stats, cancel):
    """CopyFileExW to dst + PART, then rename. Returns bytes copied."""
    part = dst + PART
    os.makedirs(os.path.dirname(long_path(dst)), exist_ok=True)
    if os.path.exists(long_path(part)):
        os.remove(long_path(part))  # leftover of an interrupted copy: ours by its suffix
    seen = [0]

    def progress(total, done, *_):
        stats.add(done - seen[0])
        seen[0] = done
        return PROGRESS_CANCEL if cancel.is_set() else PROGRESS_CONTINUE

    if winapi.IS_WINDOWS:
        cb = PROGRESS(progress)
        ok = _k.CopyFileExW(long_path(src), long_path(part), cb, None, None, flags | COPY_FILE_FAIL_IF_EXISTS)
        if not ok:
            err = ctypes.get_last_error()
            try:
                os.remove(long_path(part))
            except OSError:
                pass
            stats.add(-seen[0])
            if cancel.is_set():
                raise InterruptedError()
            raise OSError(err, ctypes.FormatError(err).strip(), src)
    else:  # tests on other systems
        shutil.copy2(src, part)
        progress(0, os.path.getsize(part))
    os.rename(long_path(part), long_path(dst))  # no overwrite: fails if the name appeared meanwhile
    stats.add(0, file_done=True)


class _Stream:
    """Forward-only 8 MiB-buffered writer. zipfile sees it as unseekable, so it never seeks back to patch
    headers (each seek would flush and make the HDD jump); the disk gets one sequential stream."""

    def __init__(self, raw):
        self.raw, self.buf, self.pos = raw, bytearray(), 0

    def write(self, b):
        self.buf += b
        self.pos += len(b)
        if len(self.buf) >= 8 << 20:
            self.raw.write(self.buf)
            self.buf.clear()
        return len(b)

    def tell(self):
        return self.pos

    def seekable(self):
        return False

    def flush(self):
        if self.buf:
            self.raw.write(self.buf)
            self.buf.clear()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.flush()


def _pack(items, dest, stats, cancel):
    """Small files of each top-level source into "<name> (small files).zip", uncompressed, written as one stream."""
    groups = {}
    for i in items:
        groups.setdefault(i["rel"].split(os.sep, 1)[0], []).append(i)
    zips = []
    for top, files in groups.items():
        target = fsutil.unique_target(os.path.join(dest, f"{top} (small files).zip"))
        part = target + PART
        try:
            with open(long_path(part), "xb") as raw, _Stream(raw) as out, \
                    zipfile.ZipFile(out, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
                for i in files:
                    if cancel.is_set():
                        raise InterruptedError()
                    with open(long_path(i["src"]), "rb") as f:
                        data = f.read()
                    info = zipfile.ZipInfo(i["rel"].replace(os.sep, "/"), time.localtime(i["mtime"])[:6])
                    z.writestr(info, data)
                    stats.add(i["size"], file_done=True)
            os.rename(long_path(part), long_path(target))
        except BaseException:
            try:
                os.remove(long_path(part))
            except OSError:
                pass
            raise
        zips.append(target)
    return zips


_busy = threading.Lock()


def run(job, sources, dest, workers=4, pack_small=False):
    from . import dockdiag
    if not _busy.acquire(blocking=False):
        raise ValueError("Ya hay una copia rápida en marcha / a fast copy is already running")
    locked = False
    try:
        locked = dockdiag._lock.acquire(False)
        if not locked:
            raise ValueError("Hay una prueba de Dock Lab o una observación activa: espera a que termine / "
                             "a Dock Lab test or transfer monitor is running")
        job.update(message='{"phase":"plan"}', progress=-1)
        p = plan(sources, dest, job)
        if not p["fits"]:
            raise ValueError("No hay espacio suficiente en el destino / not enough space on the destination")
        if winapi.IS_WINDOWS:
            _k.SetThreadExecutionState(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED: no sleep mid-copy
        stats = Stats(p["bytes"])
        cancel = threading.Event()
        errors = []
        state = {"phase": "big"}
        stop_watch = threading.Event()

        def watch():  # mirrors live numbers into the job and turns Cancel into a copy abort
            import json
            while not stop_watch.wait(0.4):
                if job.cancelled:
                    cancel.set()
                rate, avg = stats.rate(), stats.average()
                left = stats.total - stats.done
                job.update(progress=stats.done / max(1, stats.total), count=stats.files,
                           message=json.dumps({"phase": state["phase"], "rate": round(rate, 1), "avg": round(avg, 1),
                                               "peak": round(stats.peak, 1), "done": stats.done, "total": stats.total,
                                               "files": stats.files, "files_total": p["files"],
                                               "eta": round(left / 1e6 / avg) if avg > 1 else None,
                                               "ref": p["measured_write"]}))
        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        zips = []
        try:
            big = sorted((i for i in p["items"] if i["size"] >= BIG), key=lambda i: i["rel"])
            small = [i for i in p["items"] if i["size"] < BIG]
            for i in big:
                if cancel.is_set():
                    break
                job.update(current=i["rel"])
                try:
                    _copy_one(i["src"], os.path.join(p["dest"], i["rel"]), COPY_FILE_NO_BUFFERING, stats, cancel)
                except InterruptedError:
                    break
                except OSError as exc:
                    errors.append(f"{i['rel']}: {exc}")
            state["phase"] = "pack" if pack_small else "small"
            if small and not cancel.is_set():
                if pack_small:
                    job.update(current=f"{len(small)} → .zip")
                    try:
                        zips = _pack(small, p["dest"], stats, cancel)
                    except InterruptedError:
                        pass
                else:
                    def one(i):
                        if cancel.is_set():
                            return
                        try:
                            _copy_one(i["src"], os.path.join(p["dest"], i["rel"]), 0, stats, cancel)
                        except InterruptedError:
                            pass
                        except OSError as exc:
                            errors.append(f"{i['rel']}: {exc}")
                    job.update(current=f"{len(small)} small files")
                    with ThreadPoolExecutor(max(1, min(8, int(workers)))) as pool:
                        list(pool.map(one, small))
        finally:
            stop_watch.set()
            watcher.join(2)
            if winapi.IS_WINDOWS:
                _k.SetThreadExecutionState(0x80000000)
        elapsed = time.monotonic() - stats.started
        result = {"time": time.time(), "sources": list(sources), "dest": p["dest"], "files": stats.files,
                  "files_planned": p["files"], "bytes": stats.done, "seconds": round(elapsed, 1),
                  "avg": round(stats.done / 1e6 / elapsed, 1) if elapsed > 0 else None, "peak": round(stats.peak, 1),
                  "ref": p["measured_write"], "skipped": p["skipped"], "conflicts": p["conflicts"],
                  "conflict_examples": p["conflict_examples"], "errors": errors[:50], "error_count": len(errors),
                  "zips": zips, "pack_small": bool(pack_small), "workers": workers,
                  "cancelled": cancel.is_set(), "big_files": p["big_files"], "small_files": p["small_files"]}
        hist = fsutil.load_json(HISTORY, {"runs": []})
        hist["runs"] = (hist.get("runs", []) + [result])[-20:]
        fsutil.save_json(HISTORY, hist)
        return result
    finally:
        if locked:
            dockdiag._lock.release()
        _busy.release()


def history():
    return fsutil.load_json(HISTORY, {"runs": []})
