import pytest

from spacesweep import background, diskrepair


def ev(i, msg, t="2026-12-05T21:00:00"):
    return {"id": i, "time": t, "msg": msg}


ROWS = [
    ev(98, r"Volume I: (\Device\HarddiskVolume49) needs to be taken offline for a short time to perform a Spot Fix.  Please run \"CHKDSK /SPOTFIX\""),
    ev(98, r"Volume I: (\Device\HarddiskVolume50) requires an Online Scan.  An Online Scan will automatically run as part of chkdsk"),
    ev(98, r"Volume I: (\Device\HarddiskVolume51) is healthy.  No action is needed."),
    ev(98, r"Volume C: (\Device\HarddiskVolume3) is healthy.  No action is needed."),
    ev(98, r"Volume C: (\Device\HarddiskVolume3) is healthy.  No action is needed."),
    ev(140, r"The system failed to flush data to the transaction log. Corruption may occur in VolumeId: I:, DeviceName: \Device\HarddiskVolume51."),
    ev(55, r"A corruption was discovered in the file system structure on volume F:."),
    ev(98, r"Volume \\?\Volume{abc} (\Device\HarddiskVolume9) is healthy.  No action is needed."),
]


def test_parse_ntfs_counts_requests_not_healthy_mounts():
    out = diskrepair.parse_ntfs(ROWS)
    i = out["I"]
    assert (i["repair_requests"], i["online_scans"], i["log_failures"]) == (1, 1, 1)
    assert i["remounts"] == 2  # three different HarddiskVolume numbers = came back twice
    c = out["C"]
    assert c["repair_requests"] == 0 and c["remounts"] == 0 and c["last"] is None
    assert out["F"]["corruption"] == 1
    assert len(out) == 3  # GUID-only volumes can't be tied to a letter


def test_via_hub_ignores_root_hubs():
    chain = [{"name": "External USB3.0 SCSI Disk Device"}, {"name": "USB Attached SCSI (UAS) Mass Storage Device"},
             {"name": "Generic USB Hub"}, {"name": "USB Root Hub (USB 3.0)"}]
    assert diskrepair.via_hub(chain) == ["Generic USB Hub"]
    assert diskrepair.via_hub([]) == []


def test_assess():
    status, notes = diskrepair.assess({"dirty": True, "hubs": ["Generic USB Hub"],
                                       "ntfs": {"remounts": 22, "repair_requests": 9, "online_scans": 22, "log_failures": 8},
                                       "disk_events": {"retries": 24, "errors": 184}})
    assert status == "bad"
    assert [n["key"] for n in notes] == ["dirty", "reconnects", "requests", "retries", "hub"]
    assert notes[2]["n"] == 31 and notes[2]["lost"] == 8
    assert diskrepair.assess({"dirty": False, "ntfs": {}, "disk_events": {}}) == ("ok", [])
    assert diskrepair.assess({"dirty": False, "ntfs": {"remounts": 1}, "disk_events": {"retries": 2}})[0] == "ok"


def test_command_is_safe():
    cmd = diskrepair.command("i", r"C:\tmp\o.txt")
    assert "chkdsk I: /f /x" in cmd and r'>"C:\tmp\o.txt"' in cmd and cmd.endswith('exit !errorlevel!"')
    for bad in ("1", "&", ""):
        with pytest.raises(ValueError):
            diskrepair.command(bad, "x")


def test_repair_refuses_system_drive(monkeypatch):
    monkeypatch.setenv("SystemDrive", "C:")
    monkeypatch.setattr(diskrepair.usbdisks, "_ps", lambda *a, **k: [{"letter": "C", "dirty": True}])
    with pytest.raises(ValueError):
        diskrepair.repair(None, "C")
    with pytest.raises(ValueError):
        diskrepair.repair(None, "Z")  # not connected


def test_tray_warns_once_per_flagged_disk():
    m = background.Monitor()
    first = m.repair_step(["I", "F"], 1000)
    assert [x["key"] for x in first] == ["I", "F"] and all(x["page"] == "dock" for x in first)
    assert m.repair_step(["I"], 2000) == []  # cooldown
    assert len(m.repair_step(["I"], 1000 + 6 * 3600 + 1)) == 1
