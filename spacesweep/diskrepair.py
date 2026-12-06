"""Disk repair: find volumes Windows wants to "scan and fix", show why, and run chkdsk when the user asks.

Windows keeps asking to repair a drive while NTFS has the volume's dirty bit set. It gets set again every time
the disk drops off in the middle of a write, so the useful answer is two-fold: repair it once (chkdsk /f) and
show how often it is disconnecting, which is the real cause. Nothing here runs without the user pressing Repair.
"""
import ctypes
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from . import fsutil, usbdisks, winapi

# One row per lettered volume, with the physical disk it lives on.
VOLUMES_PS = r"""
$ErrorActionPreference='SilentlyContinue'
$map=@{}
foreach($d in Get-CimInstance Win32_DiskDrive) {
 foreach($p in Get-CimAssociatedInstance -InputObject $d -Association Win32_DiskDriveToDiskPartition) {
  foreach($v in Get-CimAssociatedInstance -InputObject $p -Association Win32_LogicalDiskToPartition) {
   $map[$v.DeviceID]=$d
  }
 }
}
$out=@()
foreach($v in Get-CimInstance Win32_Volume -Filter 'DriveType=2 OR DriveType=3') {
 if(-not $v.DriveLetter){continue}
 $d=$map[$v.DriveLetter]
 $out+=[pscustomobject]@{letter=$v.DriveLetter.Substring(0,1); label=$v.Label; fs=$v.FileSystem; size=$v.Capacity; free=$v.FreeSpace;
  dirty=[bool]$v.DirtyBitSet; number=$(if($d){$d.Index}else{$null}); model=$(if($d){$d.Model}else{$null});
  bus=$(if($d){$d.InterfaceType}else{$null}); instance=$(if($d){$d.PNPDeviceID}else{$null})}
}
ConvertTo-Json -InputObject @($out) -Compress
"""
# NTFS: 55 corruption found, 98 "needs a Spot Fix" (what triggers the Scan and fix prompt), 137/140 failed log writes.
NTFS_PS = r"""
$ev=Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-Ntfs';Id=55,98,137,140;StartTime=(Get-Date).AddDays(-%d)} -ErrorAction SilentlyContinue
ConvertTo-Json -InputObject @($ev | ForEach-Object {[pscustomobject]@{id=$_.Id;time=$_.TimeCreated.ToString('s');msg=($_.Message -split "`n")[0]}}) -Compress
"""
DAYS = 7
RESULTS = {0: "clean", 1: "fixed", 2: "cleaned", 3: "failed"}


def parse_ntfs(rows):
    """NTFS event rows -> {letter: {"repair_requests", "corruption", "log_failures", "remounts", "last"}}.

    Each time a USB disk reconnects Windows gives it a new \\Device\\HarddiskVolumeNN, so the number of
    different NN behind one letter counts how many times that volume came back.
    """
    out = {}
    for r in rows or []:
        msg = r.get("msg", "")
        m = re.search(r"Volume ([A-Z]):", msg) or re.search(r"\b([A-Z]):", msg)
        if not m:
            continue
        e = out.setdefault(m.group(1), {"repair_requests": 0, "online_scans": 0, "corruption": 0, "log_failures": 0,
                                        "_vols": set(), "last": None})
        v = re.search(r"HarddiskVolume(\d+)", msg)
        if v:
            e["_vols"].add(v.group(1))  # every mount logs one, healthy or not
        eid, low = r.get("id"), msg.lower()
        if eid == 98:
            # 98 is also "is healthy, no action is needed" on every mount: only the requests count.
            kind = ("online_scans" if "online scan" in low else
                    "repair_requests" if ("spot fix" in low or "chkdsk" in low) else None)
        else:
            kind = "corruption" if eid == 55 else "log_failures"
        if kind:
            e[kind] += 1
            e["last"] = max(e["last"] or "", r.get("time", ""))
    for e in out.values():
        e["remounts"] = max(0, len(e.pop("_vols")) - 1)
    return out


def via_hub(chain):
    """Names of the external USB hubs between the disk and the PC (a root hub doesn't count)."""
    return [c.get("name") for c in chain or []
            if "hub" in (c.get("name") or "").lower() and "root" not in (c.get("name") or "").lower()]


def assess(vol):
    """What the user should know about one volume, in order of importance."""
    notes, ev = [], vol.get("ntfs") or {}
    retries = (vol.get("disk_events") or {}).get("retries", 0) + (vol.get("disk_events") or {}).get("errors", 0)
    if vol.get("dirty"):
        notes.append({"level": "bad", "key": "dirty"})
    if ev.get("corruption"):
        notes.append({"level": "bad", "key": "corruption", "n": ev["corruption"]})
    if ev.get("remounts", 0) >= 3:
        notes.append({"level": "warn", "key": "reconnects", "n": ev["remounts"]})
    if ev.get("repair_requests") or ev.get("online_scans") or ev.get("log_failures"):
        notes.append({"level": "warn", "key": "requests", "n": ev.get("repair_requests", 0) + ev.get("online_scans", 0),
                      "lost": ev.get("log_failures", 0)})
    if retries >= 10:
        notes.append({"level": "warn", "key": "retries", "n": retries})
    if vol.get("hubs") and (vol.get("dirty") or ev.get("repair_requests")):
        notes.append({"level": "warn", "key": "hub", "hub": vol["hubs"][0]})
    status = "bad" if any(n["level"] == "bad" for n in notes) else "warn" if notes else "ok"
    return status, notes


def scan(job=None):
    if job:
        job.update(current="Volúmenes", progress=-1)
    vols = usbdisks._ps(VOLUMES_PS, 40)
    if vols is None:
        raise RuntimeError("Windows no respondió al consultar los volúmenes. Vuelve a intentarlo.")
    if job:
        job.update(current="Registro de Windows")
    ntfs = parse_ntfs(usbdisks._ps(NTFS_PS % DAYS, 60) or [])
    disk = usbdisks.disk_events(DAYS)["by_disk"]
    system = os.environ.get("SystemDrive", "C:")[0].upper()
    rows = []
    for v in sorted(vols, key=lambda x: x["letter"]):
        v["system"] = v["letter"].upper() == system
        v["ntfs"] = ntfs.get(v["letter"], {})
        v["disk_events"] = disk.get(v.get("number"), {}) if v.get("number") is not None else {}
        v["hubs"] = via_hub(usbdisks.device_chain(v["instance"])) if v.get("instance") and v.get("bus") != "IDE" else []
        v["status"], v["notes"] = assess(v)
        v["can_repair"] = not v["system"] and (v.get("fs") or "").upper() in ("NTFS", "EXFAT", "FAT32", "FAT")
        rows.append(v)
    return {"time": time.time(), "days": DAYS, "volumes": rows, "admin": winapi.is_admin(),
            "history": fsutil.load_json("disk-repairs.json", [])[-10:]}


def dirty_letters():
    """Letters whose dirty bit is set right now (cheap; used by the background monitor)."""
    return [v["letter"] for v in usbdisks._ps(VOLUMES_PS, 40) or [] if v.get("dirty") and v.get("letter")]


def command(letter, out_file):
    """cmd.exe parameters that run chkdsk /f /x on one volume, write its output to out_file and exit with its code."""
    letter = str(letter)[:1].upper()
    if not re.fullmatch(r"[A-Z]", letter):
        raise ValueError("Unidad no válida")
    return f'/d /v:on /c "chcp 65001>nul & chkdsk {letter}: /f /x >"{out_file}" 2>&1 & exit !errorlevel!"'


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("fMask", ctypes.c_ulong), ("hwnd", ctypes.c_void_p),
                ("lpVerb", ctypes.c_wchar_p), ("lpFile", ctypes.c_wchar_p), ("lpParameters", ctypes.c_wchar_p),
                ("lpDirectory", ctypes.c_wchar_p), ("nShow", ctypes.c_int), ("hInstApp", ctypes.c_void_p),
                ("lpIDList", ctypes.c_void_p), ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p),
                ("dwHotKey", ctypes.c_uint32), ("hIconOrMonitor", ctypes.c_void_p), ("hProcess", ctypes.c_void_p)]


def _run_elevated(params, job, timeout):
    """cmd.exe with a UAC prompt, hidden window; returns its exit code."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    s = ctypes.WinDLL("shell32", use_last_error=True)
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    info = _ShellExecuteInfo(cbSize=ctypes.sizeof(_ShellExecuteInfo), fMask=0x40,  # SEE_MASK_NOCLOSEPROCESS
                             lpVerb="runas", lpFile="cmd.exe", lpParameters=params, nShow=0)
    if not s.ShellExecuteExW(ctypes.byref(info)):
        if ctypes.get_last_error() == 1223:
            raise ValueError("Cancelaste el permiso de administrador. No se reparó nada.")
        raise OSError(ctypes.get_last_error(), "No se pudo iniciar chkdsk")
    try:
        deadline = time.monotonic() + timeout
        while k.WaitForSingleObject(info.hProcess, 500) == 0x102:  # WAIT_TIMEOUT
            if job:
                job.check()  # a cancel stops waiting; chkdsk itself is left to finish safely
            if time.monotonic() > deadline:
                raise TimeoutError("chkdsk sigue trabajando después de " + str(timeout // 60) + " minutos.")
        code = ctypes.c_uint32()
        k.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
        return code.value
    finally:
        k.CloseHandle(info.hProcess)


def _read(path):
    raw = Path(path).read_bytes() if Path(path).exists() else b""
    text = raw.decode("utf-8", errors="replace")
    if text.count("�") > 3:
        text = raw.decode("oem" if winapi.IS_WINDOWS else "latin-1", errors="replace")
    return [line.rstrip() for line in text.replace("\r", "\n").split("\n") if line.strip()]


def repair(job, letter, timeout=4 * 3600):
    """chkdsk <letter>: /f /x. Takes the dock I/O lock so it never runs during a fast copy or a speed test."""
    from .dockdiag import _lock
    letter = str(letter)[:1].upper()
    vol = next((v for v in usbdisks._ps(VOLUMES_PS, 40) or [] if v.get("letter") == letter), None)
    if not vol:
        raise ValueError(f"{letter}: no está conectado.")
    if letter == os.environ.get("SystemDrive", "C:")[0].upper():
        raise ValueError("La unidad del sistema solo se repara al reiniciar Windows.")
    if not _lock.acquire(blocking=False):
        raise ValueError("Hay una copia o una prueba de disco en marcha. Espera a que termine.")
    try:
        with tempfile.TemporaryDirectory(prefix="SpaceSweep-chkdsk-") as folder:
            out = os.path.join(folder, "chkdsk.txt")
            params = command(letter, out)
            job.update(current=f"chkdsk {letter}: /f", progress=-1,
                       message=f"Reparando {letter}:. Puede tardar varios minutos; no desconectes el disco.")
            start = time.time()
            if winapi.is_admin():
                p = subprocess.Popen("cmd.exe " + params, creationflags=winapi.CREATE_NO_WINDOW)
                while p.poll() is None:
                    job.check()
                    time.sleep(.5)
                code = p.returncode
            else:
                code = _run_elevated(params, job, timeout)
            lines = _read(out)
        after = next((v for v in usbdisks._ps(VOLUMES_PS, 40) or [] if v.get("letter") == letter), {})
        result = {"time": start, "letter": letter, "label": vol.get("label"), "code": code,
                  "result": RESULTS.get(code, "failed"), "seconds": round(time.time() - start),
                  "dirty_before": bool(vol.get("dirty")), "dirty_after": after.get("dirty"),
                  "output": lines[-40:]}
        log = fsutil.load_json("disk-repairs.json", [])
        fsutil.save_json("disk-repairs.json", (log + [{k: v for k, v in result.items() if k != "output"}])[-50:])
        return result
    finally:
        _lock.release()
