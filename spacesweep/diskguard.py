"""Turn one problem disk off in Windows, and back on.

A failing disk in a USB dock can make Windows run Error Checking on it and block
Explorer every time the dock is plugged in. Disabling only that disk's device (what
Device Manager does) stops Windows from mounting or touching it, keeps the other
disks of the dock working, and Windows remembers it across reconnects and restarts.

Finding the disk behind a letter uses IOCTL_STORAGE_GET_DEVICE_NUMBER on handles
opened with no access rights, so no data is read; each lookup still runs with a
time limit because a dying disk can block even that.
"""

import ctypes
import re
import threading
import time
import uuid
from ctypes import wintypes

from . import fsutil, winapi

GUID_DEVINTERFACE_DISK = "53f56307-b6bf-11d0-94f2-00a0c91efb8b"
IOCTL_STORAGE_GET_DEVICE_NUMBER = 0x2D1080
LOOKUP_TIMEOUT = 8.0
SETTINGS_KEY = "disabled_disks"
_INSTANCE_RE = re.compile(r"^[A-Za-z0-9_&\\.#{}\-]+$")
ERROR_CANCELLED = 1223

if winapi.IS_WINDOWS:
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateFileW.restype = wintypes.HANDLE
    _k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                 wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _k32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                     ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _cm = ctypes.WinDLL("cfgmgr32")
    _cm.CM_Get_Device_Interface_List_SizeW.argtypes = [ctypes.POINTER(wintypes.ULONG), ctypes.c_void_p,
                                                       wintypes.LPCWSTR, wintypes.ULONG]
    _cm.CM_Get_Device_Interface_ListW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.LPWSTR,
                                                  wintypes.ULONG, wintypes.ULONG]
INVALID = wintypes.HANDLE(-1).value


def interface_to_instance(path):
    r"""\\?\usbstor#disk&ven_x#123&0#{53f5...} -> USBSTOR\DISK&VEN_X\123&0 (the device's instance id)."""
    p = re.sub(r"^\\\\[?.]\\", "", path)
    p = re.sub(r"#\{[0-9a-fA-F-]+\}$", "", p)
    return p.replace("#", "\\").upper()


def valid_instance(instance):
    return bool(instance) and len(instance) < 400 and bool(_INSTANCE_RE.match(instance))


def _device_number(path):
    """Disk number behind a volume (\\\\.\\I:) or disk interface path, or None. Opens with no access: reads no data."""
    h = _k32.CreateFileW(path, 0, 3, None, 3, 0, None)  # FILE_SHARE_READ|WRITE, OPEN_EXISTING
    if not h or h == INVALID:
        return None
    try:
        out = (wintypes.DWORD * 3)()  # STORAGE_DEVICE_NUMBER: DeviceType, DeviceNumber, PartitionNumber
        got = wintypes.DWORD()
        if not _k32.DeviceIoControl(h, IOCTL_STORAGE_GET_DEVICE_NUMBER, None, 0, out, ctypes.sizeof(out),
                                    ctypes.byref(got), None):
            return None
        return int(out[1])
    finally:
        _k32.CloseHandle(h)


def _disk_interfaces():
    guid = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(GUID_DEVINTERFACE_DISK).bytes_le)
    size = wintypes.ULONG()
    if _cm.CM_Get_Device_Interface_List_SizeW(ctypes.byref(size), ctypes.byref(guid), None, 0) != 0 or size.value < 2:
        return []
    buf = ctypes.create_unicode_buffer(size.value)
    if _cm.CM_Get_Device_Interface_ListW(ctypes.byref(guid), None, buf, size.value, 0) != 0:
        return []
    return [p for p in buf[:size.value].split("\0") if p]


def _lookup(letter, out):
    num = _device_number(f"\\\\.\\{letter}:")
    if num is None:
        out["error"] = "not_found"
        return
    for path in _disk_interfaces():
        if _device_number(path) == num:
            from .usbdisks import CM_DRP_DEVICEDESC, CM_DRP_FRIENDLYNAME, _devnode, _prop
            inst = interface_to_instance(path)
            dn = _devnode(inst)
            name = (_prop(dn, CM_DRP_FRIENDLYNAME) or _prop(dn, CM_DRP_DEVICEDESC)) if dn else None
            out["disk"] = {"letter": letter, "number": num, "instance": inst, "name": name or inst.split("\\")[1]}
            return
    out["error"] = "not_found"


def disk_for_letter(letter, timeout=LOOKUP_TIMEOUT):
    """{"letter", "number", "instance", "name"} or {"error": "not_found" | "timeout" | "system"}."""
    letter = (letter or "").strip(":\\/ ").upper()
    if not winapi.IS_WINDOWS or not re.fullmatch(r"[A-Z]", letter):
        return {"error": "not_found"}
    import os
    if f"{letter}:" == os.environ.get("SystemDrive", "C:").upper():
        return {"error": "system"}
    out = {}
    t = threading.Thread(target=_lookup, args=(letter, out), daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        return {"error": "timeout"}
    if "disk" in out and system_disk_number() == out["disk"]["number"]:
        return {"error": "system"}
    return out.get("disk") or {"error": out.get("error", "not_found")}


def system_disk_number():
    import os
    return _device_number("\\\\.\\" + os.environ.get("SystemDrive", "C:")) if winapi.IS_WINDOWS else None


def _pnputil(action, instance):
    """Run pnputil /enable-device or /disable-device, elevated through UAC when SpaceSweep isn't admin. -> exit code."""
    if winapi.is_admin():
        rc, _ = winapi.run_hidden(["pnputil", action, instance], timeout=120)
        return rc
    script = ("try { $p = Start-Process -FilePath pnputil -ArgumentList '%s','\"%s\"' -Verb RunAs -WindowStyle Hidden "
              "-Wait -PassThru -ErrorAction Stop; exit $p.ExitCode } catch { exit %d }") % (action, instance, ERROR_CANCELLED)
    rc, _ = winapi.run_hidden(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=300)
    return rc


def _result(rc):
    if rc in (0, 3010):
        return {"ok": True, "reboot": rc == 3010}
    return {"ok": False, "error": "cancelled" if rc == ERROR_CANCELLED else "failed", "code": rc}


def disabled_list():
    return fsutil.load_json("settings.json", {}).get(SETTINGS_KEY, [])


def _save_list(items):
    settings = fsutil.load_json("settings.json", {})
    settings[SETTINGS_KEY] = items
    fsutil.save_json("settings.json", settings)


def disable(instance, info=None, job=None):
    """Turn the disk off. info (letter, label, name, size) is kept so the UI can show what to turn back on."""
    if not valid_instance(instance):
        raise ValueError("bad device id")
    if job:
        job.update(message="disable", progress=-1)
    res = _result(_pnputil("/disable-device", instance))
    if res["ok"]:
        info = {k: v for k, v in (info or {}).items() if k in ("letter", "label", "name", "size", "number")}
        items = [d for d in disabled_list() if d.get("instance", "").upper() != instance.upper()]
        items.append({**info, "instance": instance.upper(), "when": time.strftime("%Y-%m-%dT%H:%M:%S")})
        _save_list(items)
    return res


def enable(instance, job=None):
    if not valid_instance(instance):
        raise ValueError("bad device id")
    if job:
        job.update(message="enable", progress=-1)
    res = _result(_pnputil("/enable-device", instance))
    if res["ok"]:
        _save_list([d for d in disabled_list() if d.get("instance", "").upper() != instance.upper()])
    return res


def forget(instance):
    """Drop a disk from the list without touching Windows (e.g. it was re-enabled in Device Manager)."""
    _save_list([d for d in disabled_list() if d.get("instance", "").upper() != (instance or "").upper()])
    return disabled_list()
