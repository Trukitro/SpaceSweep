"""Disk speed test: sequential write and read of a temporary file, bypassing the Windows cache.

FILE_FLAG_NO_BUFFERING makes Windows talk to the disk itself instead of RAM, so
the numbers are the drive + its USB link, not the page cache. Testing several
disks *at the same time* shows how much a dock shares one USB connection.
The temporary file is always deleted, even if the test fails or is cancelled.
"""

import ctypes
import os
import shutil
import threading
import time
from ctypes import wintypes

from . import winapi

BLOCK = 4 * 1024 * 1024
MARGIN = 1024 ** 3
GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
NO_BUFFERING, WRITE_THROUGH = 0x20000000, 0x80000000

if winapi.IS_WINDOWS:
    _k = ctypes.WinDLL("kernel32", use_last_error=True)
    _k.CreateFileW.restype = wintypes.HANDLE
    _k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                               wintypes.DWORD, wintypes.HANDLE]
    _k.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    _k.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    _k.CloseHandle.argtypes = [wintypes.HANDLE]
    _k.VirtualAlloc.restype = ctypes.c_void_p
    _k.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
    _k.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
INVALID = wintypes.HANDLE(-1).value


def _open(path, write):
    access = GENERIC_WRITE if write else GENERIC_READ
    flags = NO_BUFFERING | (WRITE_THROUGH if write else 0)
    h = _k.CreateFileW(path, access, 0, None, 2 if write else 3, flags, None)  # CREATE_ALWAYS / OPEN_EXISTING
    if h in (None, INVALID):
        raise OSError(ctypes.get_last_error(), f"cannot open {path}")
    return h


def hash_uncached(path, job=None, on_bytes=None):
    """BLAKE2 of a file as the disk returns it, not as Windows remembers it in RAM."""
    import hashlib
    h = hashlib.blake2b(digest_size=16)
    if not winapi.IS_WINDOWS:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(BLOCK), b""):
                h.update(chunk)
                if job:
                    job.check()
                if on_bytes:
                    on_bytes(len(chunk))
        return h.hexdigest()
    handle = _k.CreateFileW(path, GENERIC_READ, 1, None, 3, NO_BUFFERING, None)  # share read, OPEN_EXISTING
    if handle in (None, INVALID):
        raise OSError(ctypes.get_last_error(), f"cannot open {path}")
    buf = _k.VirtualAlloc(None, BLOCK, 0x3000, 0x04)
    done = wintypes.DWORD()
    try:
        while True:
            if not _k.ReadFile(handle, buf, BLOCK, ctypes.byref(done), None):
                err = ctypes.get_last_error()
                if err == 38:  # ERROR_HANDLE_EOF
                    break
                raise OSError(err, f"read failed: {path}")
            if not done.value:
                break
            h.update((ctypes.c_char * done.value).from_address(buf))
            if job:
                job.check()
            if on_bytes:
                on_bytes(done.value)
            if done.value < BLOCK:
                break
    finally:
        _k.VirtualFree(buf, 0, 0x8000)
        _k.CloseHandle(handle)
    return h.hexdigest()


def test_drive(root, mb=256, job=None, progress=None):
    """Write then read `mb` MiB on `root` (e.g. 'H:\\'). Returns MB/s for each, or an error message."""
    result = {"root": root, "mb": mb, "write_mbs": None, "read_mbs": None, "error": None}
    if not winapi.IS_WINDOWS:
        result["error"] = "Windows only"
        return result
    try:
        if shutil.disk_usage(root).free < mb * 1024 * 1024 + MARGIN:
            raise OSError("not enough free space")
    except OSError as exc:
        result["error"] = str(exc)
        return result
    name = f"SpaceSweep-speedtest-{os.getpid()}-{threading.get_ident()}.tmp"
    path = os.path.join(root, name)
    try:
        open(path, "wb").close()  # the system drive's root isn't writable without admin
    except OSError:
        import tempfile
        tmp = tempfile.gettempdir()
        if os.path.splitdrive(tmp)[0].upper() != os.path.splitdrive(root)[0].upper():
            result["error"] = "no write access on this drive's root"
            return result
        path = os.path.join(tmp, name)
    blocks = max(1, mb * 1024 * 1024 // BLOCK)
    buf = _k.VirtualAlloc(None, BLOCK, 0x3000, 0x04)  # page-aligned, as NO_BUFFERING requires
    try:
        ctypes.memmove(buf, os.urandom(BLOCK), BLOCK)  # random data: no compression shortcut
        done = wintypes.DWORD()
        h = _open(path, True)
        try:
            t = time.perf_counter()
            for i in range(blocks):
                if not _k.WriteFile(h, buf, BLOCK, ctypes.byref(done), None) or done.value != BLOCK:
                    raise OSError(ctypes.get_last_error(), "write failed")
                if job:
                    job.check()
                if progress:
                    progress(root, "write", (i + 1) / blocks)
            result["write_mbs"] = round(blocks * BLOCK / 1e6 / (time.perf_counter() - t), 1)
        finally:
            _k.CloseHandle(h)
        h = _open(path, False)
        try:
            t = time.perf_counter()
            for i in range(blocks):
                if not _k.ReadFile(h, buf, BLOCK, ctypes.byref(done), None) or done.value != BLOCK:
                    raise OSError(ctypes.get_last_error(), "read failed")
                if job:
                    job.check()
                if progress:
                    progress(root, "read", (i + 1) / blocks)
            result["read_mbs"] = round(blocks * BLOCK / 1e6 / (time.perf_counter() - t), 1)
        finally:
            _k.CloseHandle(h)
    except OSError as exc:
        result["error"] = str(exc)
    finally:
        _k.VirtualFree(buf, 0, 0x8000)
        try:
            os.remove(path)
        except OSError:
            pass
    return result


def test_many(job, roots, mb=256, together=False):
    """One drive after another, or all at once (shows the shared USB link's real ceiling)."""
    state = {}

    def progress(root, phase, frac):
        state[root] = (phase, frac)
        avg = sum(f for _, f in state.values()) / max(1, len(roots))
        job.update(current=f"{root} {phase}", progress=avg / 2 + (0.5 if all(p == "read" for p, _ in state.values()) and together else 0))

    if together:
        results = [None] * len(roots)
        threads = [threading.Thread(target=lambda i=i, r=r: results.__setitem__(i, test_drive(r, mb, job, progress)))
                   for i, r in enumerate(roots)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
    else:
        results = []
        for i, r in enumerate(roots):
            job.update(message="bench", current=r, progress=i / len(roots))
            results.append(test_drive(r, mb, job))
    ok = [r for r in results if not r["error"]]
    return {"together": together, "mb": mb, "results": results,
            "total_write": round(sum(r["write_mbs"] for r in ok), 1) if ok else None,
            "total_read": round(sum(r["read_mbs"] for r in ok), 1) if ok else None}
