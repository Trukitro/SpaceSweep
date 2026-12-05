"""USB disks and docks: how each one is really connected, and what is slowing it down.

For every USB disk: the dock/bridge it sits behind, the hubs in between, the
speed the port actually negotiated (asked from the hub with the same IOCTLs
USBView uses), the storage driver (UASP or the older BOT/USBSTOR), recent
Windows disk errors, and USB selective suspend. Then plain-language findings
with how to fix each one. Read-only; no administrator rights needed.
"""

import ctypes
import json
import re
import subprocess
from ctypes import wintypes

from . import winapi

HUB_GUID = "{f18a0e88-c30c-11d0-8815-00a0c906bed8}"
IOCTL_NODE_INFO = 0x220408
IOCTL_CONN_INFO_EX = 0x220448
IOCTL_CONN_INFO_EX_V2 = 0x22045C
SPEEDS = {0: "low", 1: "full", 2: "high", 3: "super"}
MBPS = {"low": 1.5, "full": 12, "high": 480, "super": 5000, "superplus": 10000}

# USB-to-SATA bridge makers seen in docks and enclosures.
BRIDGES = {"152D": "JMicron", "174C": "ASMedia", "0BDA": "Realtek", "2109": "VIA Labs", "1058": "Western Digital",
           "0BC2": "Seagate", "04E8": "Samsung", "1F75": "Innostor", "7825": "Other World Computing", "067B": "Prolific",
           "05E3": "Genesys Logic", "0080": "Unknown"}
# Hub chips motherboards use internally to feed their USB 2.0-only ports.
USB2_ONBOARD_HUBS = {("05E3", "0608"), ("05E3", "0610"), ("1A40", "0101"), ("214B", "7250")}

if winapi.IS_WINDOWS:
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateFileW.restype = wintypes.HANDLE
    _k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                 wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _k32.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                     ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
INVALID = wintypes.HANDLE(-1).value

# ---------------------------------------------------------------- device tree (cfgmgr32: microseconds per call)
CM_DRP_DEVICEDESC, CM_DRP_SERVICE, CM_DRP_FRIENDLYNAME, CM_DRP_LOCATION_INFORMATION = 0x01, 0x05, 0x0D, 0x0E
if winapi.IS_WINDOWS:
    _cm = ctypes.WinDLL("cfgmgr32")
    _cm.CM_Locate_DevNodeW.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.LPCWSTR, wintypes.ULONG]
    _cm.CM_Get_Parent.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD, wintypes.ULONG]
    _cm.CM_Get_Device_IDW.argtypes = [wintypes.DWORD, wintypes.LPWSTR, wintypes.ULONG, wintypes.ULONG]
    _cm.CM_Get_DevNode_Registry_PropertyW.argtypes = [wintypes.DWORD, wintypes.ULONG, ctypes.c_void_p, ctypes.c_void_p,
                                                      ctypes.POINTER(wintypes.ULONG), wintypes.ULONG]


def _devnode(instance_id):
    dn = wintypes.DWORD()
    return dn.value if _cm.CM_Locate_DevNodeW(ctypes.byref(dn), instance_id, 0) == 0 else None


def _dev_id(dn):
    buf = ctypes.create_unicode_buffer(512)
    return buf.value if _cm.CM_Get_Device_IDW(dn, buf, 512, 0) == 0 else None


def _prop(dn, prop):
    buf = ctypes.create_unicode_buffer(512)
    size = wintypes.ULONG(ctypes.sizeof(buf))
    return buf.value if _cm.CM_Get_DevNode_Registry_PropertyW(dn, prop, None, buf, ctypes.byref(size), 0) == 0 else None


def device_chain(instance_id, depth=8):
    """[{id, name, service, location}] from the given device up to (and including) the USB host controller."""
    chain = []
    dn = _devnode(instance_id) if winapi.IS_WINDOWS else None
    while dn and len(chain) < depth:
        svc = _prop(dn, CM_DRP_SERVICE)
        chain.append({"id": _dev_id(dn), "name": _prop(dn, CM_DRP_FRIENDLYNAME) or _prop(dn, CM_DRP_DEVICEDESC),
                      "service": svc, "location": _prop(dn, CM_DRP_LOCATION_INFORMATION)})
        if (svc or "").upper() == "USBXHCI":
            break
        parent = wintypes.DWORD()
        dn = parent.value if _cm.CM_Get_Parent(ctypes.byref(parent), dn, 0) == 0 else None
    return chain


def _ps(script, timeout=60):
    rc, out = winapi.run_hidden(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=timeout)
    out = out.strip()
    if rc != 0 or not out:
        return None
    try:
        return json.loads(out[out.find("[") if out.lstrip().startswith("[") else out.find("{"):])
    except ValueError:
        return None


# ---------------------------------------------------------------- hub ports (ctypes IOCTLs)

def parse_conn_info(raw):
    """USB_NODE_CONNECTION_INFORMATION_EX (packed) -> dict.

    A port whose device descriptor reads VID/PID 0000 has a device that failed to enumerate (resetting,
    under-powered, bad cable): its speed byte is meaningless, so it is reported as None.
    """
    vid, pid = int.from_bytes(raw[12:14], "little"), int.from_bytes(raw[14:16], "little")
    return {"vid": f"{vid:04X}", "pid": f"{pid:04X}",
            "speed": SPEEDS.get(raw[23], str(raw[23])) if vid or pid else None, "is_hub": bool(raw[24]),
            "connected": int.from_bytes(raw[31:35], "little") == 1}


def parse_v2(raw):
    """USB_NODE_CONNECTION_INFORMATION_EX_V2 -> (port supports USB3, operating at SuperSpeed, device SS-capable, SS+)."""
    protos = int.from_bytes(raw[8:12], "little")
    flags = int.from_bytes(raw[12:16], "little")
    return {"port_usb3": bool(protos & 4), "ss_now": bool(flags & 1), "ss_capable": bool(flags & 2),
            "ssplus_now": bool(flags & 4)}


def apply_v2(port, raw):
    """EX only reports through HighSpeed on some USB3 hubs; V2 is authoritative."""
    port.update(parse_v2(raw))
    if port.get('speed') is not None:
        if port.get('ssplus_now'):
            port['speed'] = 'superplus'
        elif port.get('ss_now'):
            port['speed'] = 'super'
    return port


def hub_ports(instance_id):
    """Every port of one hub: what is connected and at what speed. None if the hub can't be opened."""
    if not winapi.IS_WINDOWS:
        return None
    path = "\\\\?\\" + instance_id.replace("\\", "#") + "#" + HUB_GUID
    h = _k32.CreateFileW(path, 0x80000000, 0x3, None, 3, 0, None)
    if h in (None, INVALID):
        return None
    try:
        ret = wintypes.DWORD()
        node = (ctypes.c_ubyte * 76)()
        if not _k32.DeviceIoControl(h, IOCTL_NODE_INFO, node, 76, node, 76, ctypes.byref(ret), None):
            return None
        ports = []
        for i in range(1, node[6] + 1):
            buf = (ctypes.c_ubyte * 512)()
            ctypes.memmove(buf, ctypes.byref(ctypes.c_ulong(i)), 4)
            if not _k32.DeviceIoControl(h, IOCTL_CONN_INFO_EX, buf, 512, buf, 512, ctypes.byref(ret), None):
                continue
            port = {"port": i, **parse_conn_info(bytes(buf))}
            v2 = (ctypes.c_ubyte * 16)()
            ctypes.memmove(v2, ctypes.byref(ctypes.c_ulong(i)), 4)
            ctypes.memmove(ctypes.byref(v2, 4), ctypes.byref(ctypes.c_ulong(16)), 4)
            ctypes.memmove(ctypes.byref(v2, 8), ctypes.byref(ctypes.c_ulong(0b111)), 4)
            if _k32.DeviceIoControl(h, IOCTL_CONN_INFO_EX_V2, v2, 16, v2, 16, ctypes.byref(ret), None):
                apply_v2(port, bytes(v2))
            ports.append(port)
        return ports
    finally:
        _k32.CloseHandle(h)


# ---------------------------------------------------------------- topology (one PowerShell pass)

TOPOLOGY_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$out = @()
$phys = @{}; Get-PhysicalDisk | ForEach-Object { $phys[[string]$_.DeviceId] = [string]$_.MediaType }
foreach ($d in Get-Disk | Where-Object BusType -eq 'USB') {
  $inst = ($d.Path -replace '^\\\\\?\\', '' -replace '#\{[^}]+\}$', '') -replace '#', '\'
  $chain = @()
  $vols = @(Get-Partition -DiskNumber $d.Number | Where-Object DriveLetter | ForEach-Object {
    $v = Get-Volume -DriveLetter $_.DriveLetter
    [pscustomobject]@{letter=[string]$_.DriveLetter; label=$v.FileSystemLabel; fs=$v.FileSystem; size=$v.Size; free=$v.SizeRemaining} })
  $out += [pscustomobject]@{number=$d.Number; model=$d.FriendlyName; serial=$d.SerialNumber; size=$d.Size; health=[string]$d.HealthStatus;
    media=$phys[[string]$d.Number]; disk_instance=$inst; chain=$chain; volumes=$vols}
}
ConvertTo-Json -InputObject @($out) -Depth 6 -Compress
"""


EVENTS_PS = r"""
$since = (Get-Date).AddDays(-%d)
$ev = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since; Id=51,153,157,129} -ErrorAction SilentlyContinue |
  Where-Object { $_.ProviderName -in 'disk','USBSTOR','uaspstor' }
ConvertTo-Json -InputObject @($ev | ForEach-Object { [pscustomobject]@{id=$_.Id; time=$_.TimeCreated.ToString('s'); msg=($_.Message -split "`n")[0]} }) -Compress
"""
KIND = {51: "errors", 129: "retries", 153: "retries", 157: "removed"}
RECENT_MINUTES = 15


def summarize_events(rows, now=None):
    """System-log rows -> {"by_disk": {n: counts}, "unmapped": n, "recent": n, "recent_last": iso}.

    Messages that only name \\DRnn can't be tied to a disk number: Windows hands out a new DR number every
    time a disk reconnects, so a flood of those is itself a sign of a disk that keeps dropping off.
    """
    from datetime import datetime, timedelta
    now = now or datetime.now()
    cutoff = (now - timedelta(minutes=RECENT_MINUTES)).isoformat(timespec="seconds")
    out = {"by_disk": {}, "unmapped": 0, "recent": 0, "recent_last": None}
    for r in rows:
        msg, t = r.get("msg", ""), r.get("time", "")
        if t >= cutoff:
            out["recent"] += 1
            out["recent_last"] = max(out["recent_last"] or "", t)
        m = re.search(r"(?:Harddisk|Disk )(\d+)", msg)
        if not m:
            out["unmapped"] += 1
            continue
        e = out["by_disk"].setdefault(int(m.group(1)), {"errors": 0, "retries": 0, "removed": 0, "last": None})
        e[KIND.get(r.get("id"), "errors")] += 1
        e["last"] = max(e["last"] or "", t)
    return out


def disk_events(days=30):
    return summarize_events(_ps(EVENTS_PS % days, timeout=90) or [])


def recent_events(minutes=10):
    """Disk/USB storage errors of the last few minutes (for the background monitor)."""
    ps = EVENTS_PS.replace("AddDays(-%d)", "AddMinutes(-%d)") % minutes
    return summarize_events(_ps(ps, timeout=30) or [])


def selective_suspend():
    """USB selective suspend in the active power plan: {"ac": bool, "dc": bool} or None if unknown."""
    rc, out = winapi.run_hidden(["powercfg", "/q", "SCHEME_CURRENT", "2a737441-1930-4402-8d77-b2bebba308a3",
                                 "48e6b7a6-50f5-4782-a5d4-53bb8f07e226"], timeout=20)
    vals = re.findall(r"0x([0-9a-fA-F]{8})\s*$", out, re.M)
    if rc != 0 or len(vals) < 2:
        return None
    ac, dc = (int(v, 16) for v in vals[-2:])
    return {"ac": ac == 1, "dc": dc == 1}


def disable_selective_suspend():
    """Turn USB selective suspend off in the active plan (AC and battery). Only when the user presses the button."""
    for flag in ("/setacvalueindex", "/setdcvalueindex"):
        rc, out = winapi.run_hidden(["powercfg", flag, "SCHEME_CURRENT", "2a737441-1930-4402-8d77-b2bebba308a3",
                                     "48e6b7a6-50f5-4782-a5d4-53bb8f07e226", "0"], timeout=20)
        if rc != 0:
            raise RuntimeError(out.strip())
    winapi.run_hidden(["powercfg", "/setactive", "SCHEME_CURRENT"], timeout=20)
    return selective_suspend()


# ---------------------------------------------------------------- docks present right now (cfgmgr32, instant)

def usb_storage_devices():
    """Instance ids of USB mass-storage devices (docks, enclosures, sticks) currently connected."""
    if not winapi.IS_WINDOWS:
        return []
    found = []
    for service in ("USBSTOR", "UASPStor"):
        size = wintypes.ULONG()
        flags = 0x2 | 0x100  # CM_GETIDLIST_FILTER_SERVICE | CM_GETIDLIST_FILTER_PRESENT
        if _cm.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), service, flags) != 0 or size.value < 2:
            continue
        buf = ctypes.create_unicode_buffer(size.value)
        if _cm.CM_Get_Device_ID_ListW(service, buf, size.value, flags) != 0:
            continue
        found += [i for i in buf[:size.value].split("\0") if i.upper().startswith("USB\\")]
    return found


if winapi.IS_WINDOWS:
    _cm.CM_Get_Device_ID_List_SizeW.argtypes = [ctypes.POINTER(wintypes.ULONG), wintypes.LPCWSTR, wintypes.ULONG]
    _cm.CM_Get_Device_ID_ListW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.ULONG, wintypes.ULONG]


# ---------------------------------------------------------------- putting it together

def _loc_port(location):
    m = re.search(r"Port_#(\d+)", location or "")
    return int(m.group(1)) if m else None


def _vid_pid(instance_id):
    m = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", instance_id or "", re.I)
    return (m.group(1).upper(), m.group(2).upper()) if m else (None, None)


def describe_dock(chain, ports_of):
    """chain: [dock, parent hub, ..., controller] -> connection facts for that dock."""
    usb = chain[0]
    vid, pid = _vid_pid(usb["id"])
    hubs = [c for c in chain[1:] if (c.get("service") or "").upper() in ("USBHUB3", "USBHUB")]
    parent = chain[1] if len(chain) > 1 else {}
    port_no = _loc_port(usb.get("location"))
    port = next((p for p in (ports_of(parent.get("id")) or []) if p["port"] == port_no), None) if parent else None
    external = [h for h in hubs if "ROOT_HUB" not in (h.get("id") or "").upper()]
    return {"id": usb["id"], "vid": vid, "pid": pid, "bridge": BRIDGES.get(vid, vid), "name": usb.get("name"),
            "driver": usb.get("service"), "uasp": (usb.get("service") or "").lower() == "uaspstor",
            "port": port, "port_number": port_no, "speed": (port or {}).get("speed"),
            "path": [{"name": h.get("name"), "vidpid": "%s:%s" % _vid_pid(h["id"]) if _vid_pid(h["id"])[0] else None}
                     for h in reversed(hubs)],
            "via_hub": len(external), "onboard_usb2_hub": any(_vid_pid(h["id"]) in USB2_ONBOARD_HUBS for h in external),
            "disks": []}


def build_docks(dock_chains, disks, ports_of, events):
    """Docks (even ones whose disks vanished) with their disks and findings. Pure: testable without hardware.

    dock_chains: {dock_id: chain}; disks: topology rows with "chain" (starting at their dock);
    events: output of summarize_events.
    """
    docks = {k.upper(): describe_dock(chain, ports_of) for k, chain in dock_chains.items() if chain}
    for d in disks:
        chain = d.get("chain") or []
        if not chain:
            continue
        key = (chain[0].get("id") or "").upper()
        if key not in docks:
            docks[key] = describe_dock(chain, ports_of)
        docks[key]["disks"].append({**{k: d.get(k) for k in ("number", "model", "serial", "size", "health", "media")},
                                    "instance": (d.get("disk_instance") or "").upper() or None,
                                    "volumes": d.get("volumes") or [],
                                    "events": events["by_disk"].get(d.get("number"), {})})
    only = len(docks) == 1
    for dock in docks.values():
        dock["disks"].sort(key=lambda x: x["number"])
        # Unmapped and recent events can only be attributed when a single USB storage device is connected.
        dock["unmapped_events"] = events["unmapped"] if only else 0
        dock["recent_events"] = events["recent"] if only else 0
        dock["recent_last"] = events["recent_last"] if only else None
        dock["findings"] = diagnose(dock)
    return sorted(docks.values(), key=lambda k: (k["disks"][0]["number"] if k["disks"] else 999, k["id"]))


def diagnose(dock):
    """Plain findings (level: bad / warn / ok / info) with a code the UI translates and explains."""
    f = []
    port = dock.get("port") or {}
    speed = dock.get("speed")
    if dock.get("recent_events", 0) >= 5:
        f.append({"level": "bad", "code": "unstable_now", "count": dock["recent_events"], "last": dock.get("recent_last")})
    if not dock["disks"]:
        f.append({"level": "bad", "code": "no_disks"})
    if speed in ("high", "full", "low") and port.get("ss_capable"):
        f.append({"level": "bad", "code": "usb2_link", "speed": speed})
    elif speed in ("super", "superplus"):
        f.append({"level": "ok", "code": "usb3_link", "speed": speed})
    elif speed is None:
        f.append({"level": "info", "code": "speed_unknown"})
    if dock.get("onboard_usb2_hub") and speed in ("high", "full"):
        f.append({"level": "bad", "code": "usb2_port"})
    elif dock.get("via_hub"):
        f.append({"level": "warn", "code": "via_hub", "count": dock["via_hub"]})
    if speed in ("super", "superplus") and not dock.get("uasp"):
        f.append({"level": "info", "code": "no_uasp"})
    per = {d["number"]: sum(d["events"].get(k, 0) for k in ("errors", "retries", "removed")) for d in dock["disks"]}
    errors = sum(per.values()) + dock.get("unmapped_events", 0)
    if errors:
        f.append({"level": "bad" if errors >= 10 else "warn", "code": "disk_errors", "count": errors,
                  "last": max([d["events"].get("last") or "" for d in dock["disks"]] + [dock.get("recent_last") or ""]) or None})
        if len(per) > 1:
            worst = max(per, key=per.get)
            if per[worst] >= 10 and per[worst] >= 0.45 * sum(per.values()):
                vol = next((v["letter"] for d in dock["disks"] if d["number"] == worst for v in d["volumes"]), None)
                f.append({"level": "warn", "code": "disk_hotspot", "disk": worst, "letter": vol, "count": per[worst]})
    if len(dock["disks"]) > 1:
        link = MBPS.get(speed or "", 0)
        f.append({"level": "info", "code": "shared_link", "disks": len(dock["disks"]),
                  "per_disk_mbs": round(link / 8 * 0.8 / len(dock["disks"])) if link else None})
    return f


def usb3_ports_summary(root_ports):
    """How many USB 3 ports the controller has and how many are free (for the port finder)."""
    usb3 = [p for p in root_ports if p.get("port_usb3")]
    return {"usb3_ports": len(usb3), "usb3_free": sum(1 for p in usb3 if not p.get("connected")),
            "usb3_used_superspeed": sum(1 for p in usb3 if p.get("connected") and p.get("ss_now"))}


def scan(job=None, days=30):
    if not winapi.IS_WINDOWS:
        return {"docks": [], "suspend": None, "ports": None}
    from concurrent.futures import ThreadPoolExecutor
    if job:
        job.update(message="topology", progress=-1)
    dock_chains = {d: device_chain(d) for d in usb_storage_devices()}
    with ThreadPoolExecutor(max_workers=3) as pool:  # slow, independent Windows queries at once
        f_disks = pool.submit(_ps, TOPOLOGY_PS, 25)  # Get-Disk can hang while a dock is resetting: cap it
        f_events = pool.submit(disk_events, days)
        f_suspend = pool.submit(selective_suspend)
        disks, events, suspend = f_disks.result() or [], f_events.result(), f_suspend.result()
    for d in disks:  # disk -> dock -> hubs -> controller (the disk node itself is dropped)
        d["chain"] = device_chain(d["disk_instance"])[1:]
    cache = {}

    def ports_of(hub_id):
        if hub_id and hub_id not in cache:
            cache[hub_id] = hub_ports(hub_id)
        return cache.get(hub_id)

    # Historical Disk N is not a stable identity: never blame the current occupant
    # of that number for errors logged before re-enumeration or a bay swap.
    docks = build_docks(dock_chains, disks, ports_of,
                        {"by_disk": {}, "unmapped": 0, "recent": 0, "recent_last": None})
    roots = {c["id"] for ch in list(dock_chains.values()) + [d["chain"] for d in disks] for c in ch
             if "ROOT_HUB" in (c.get("id") or "").upper()}
    root_ports = [p for r in sorted(roots) for p in (ports_of(r) or [])]
    return {"docks": docks, "suspend": suspend, "ports": usb3_ports_summary(root_ports), "days": days,
            "disks_readable": bool(disks) or not dock_chains, "system_events": events,
            "event_scope": "Historical system events; not attributed to present physical disks"}


def live():
    """Fast check for the port finder (well under a second): every USB storage device and its link speed now."""
    out = []
    for dev in usb_storage_devices():
        chain = device_chain(dev)
        if not chain:
            continue
        d = describe_dock(chain, hub_ports)
        pv = _vid_pid(chain[1]["id"]) if len(chain) > 1 else (None, None)
        out.append({k: d[k] for k in ("id", "vid", "pid", "bridge", "driver", "speed", "port_number", "via_hub", "onboard_usb2_hub")}
                   | {"ss_capable": (d["port"] or {}).get("ss_capable"), "parent_vidpid": f"{pv[0]}:{pv[1]}" if pv[0] else None})
    return out
