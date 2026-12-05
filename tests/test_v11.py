"""v1.1.0: USB disks & docks diagnosis, speed test, archive moves."""

import os
import unittest
from datetime import datetime

from spacesweep import bench, mover, usbdisks, winapi

from .test_core import TempCase


def conn_bytes(vid, pid, speed, connected=1):
    raw = bytearray(40)
    raw[12:14] = vid.to_bytes(2, "little")
    raw[14:16] = pid.to_bytes(2, "little")
    raw[23] = speed
    raw[31:35] = connected.to_bytes(4, "little")
    return bytes(raw)


DOCK = "USB\\VID_152D&PID_1561\\ABC"
HUB = "USB\\VID_05E3&PID_0610\\5&1"
ROOT = "USB\\ROOT_HUB30\\4&1"


def chain():
    return [{"id": DOCK, "service": "USBSTOR", "location": "Port_#0001.Hub_#0003", "name": "USB Mass Storage Device"},
            {"id": HUB, "service": "USBHUB3", "name": "Generic USB Hub"},
            {"id": ROOT, "service": "USBHUB3", "name": "USB Root Hub (USB 3.0)"}]


def disk(n, letter):
    return {"number": n, "model": "HDD", "size": 10**12, "volumes": [{"letter": letter, "free": 5 * 10**11}], "chain": chain()}


NO_EVENTS = {"by_disk": {}, "unmapped": 0, "recent": 0, "recent_last": None}


class UsbParseTests(unittest.TestCase):
    def test_conn_info(self):
        p = usbdisks.parse_conn_info(conn_bytes(0x152D, 0x1561, 2))
        self.assertEqual((p["vid"], p["pid"], p["speed"], p["connected"]), ("152D", "1561", "high", True))
        self.assertEqual(usbdisks.parse_conn_info(conn_bytes(0x152D, 0x1561, 3))["speed"], "super")

    def test_failed_enumeration_has_no_speed(self):
        self.assertIsNone(usbdisks.parse_conn_info(conn_bytes(0, 0, 0))["speed"])

    def test_v2_flags(self):
        raw = bytearray(16)
        raw[8:12] = (4).to_bytes(4, "little")
        raw[12:16] = (0b011).to_bytes(4, "little")
        self.assertEqual(usbdisks.parse_v2(bytes(raw)), {"port_usb3": True, "ss_now": True, "ss_capable": True, "ssplus_now": False})

    def test_summarize_events(self):
        now = datetime(2026, 12, 5, 10, 0, 0)
        rows = [{"id": 153, "msg": "retried on \\Device\\Harddisk6\\DR12", "time": "2026-12-05T09:58:00"},
                {"id": 51, "msg": "error on \\Device\\Harddisk6\\DR12", "time": "2026-12-01T09:00:00"},
                {"id": 51, "msg": "paging error on \\Device\\DR22", "time": "2026-12-05T09:59:00"}]
        s = usbdisks.summarize_events(rows, now=now)
        self.assertEqual(s["recent"], 2)
        self.assertEqual(s["unmapped"], 1)
        self.assertEqual(sum(v for k, v in s["by_disk"][6].items() if k != "last"), 2)
        self.assertEqual(s["recent_last"], "2026-12-05T09:59:00")


class UsbDiagnoseTests(unittest.TestCase):
    def ports(self, speed, ss_capable=True):
        def ports_of(hub_id):
            if hub_id == HUB:
                return [{"port": 1, "speed": speed, "ss_capable": ss_capable, "connected": True}]
            return []
        return ports_of

    def test_usb2_on_onboard_hub(self):
        docks = usbdisks.build_docks({DOCK: chain()}, [disk(4, "H"), disk(5, "I")], self.ports("high"), NO_EVENTS)
        self.assertEqual(len(docks), 1)
        d = docks[0]
        self.assertEqual((d["bridge"], d["speed"], d["uasp"], d["via_hub"]), ("JMicron", "high", False, 1))
        self.assertEqual([k["number"] for k in d["disks"]], [4, 5])
        codes = [f["code"] for f in d["findings"]]
        for c in ("usb2_link", "usb2_port", "shared_link"):
            self.assertIn(c, codes)
        self.assertNotIn("unstable_now", codes)

    def test_usb3_direct_is_ok(self):
        direct = [chain()[0], chain()[2]]
        d = usbdisks.build_docks({DOCK: direct}, [], lambda h: [{"port": 1, "speed": "super", "connected": True}]
                                 if h == ROOT else [], NO_EVENTS)[0]
        codes = [f["code"] for f in d["findings"]]
        self.assertIn("usb3_link", codes)
        self.assertIn("no_uasp", codes)
        self.assertIn("no_disks", codes)
        self.assertNotIn("via_hub", codes)

    def test_unstable_and_hotspot(self):
        events = {"by_disk": {4: {"errors": 2, "retries": 0, "removed": 0, "last": "2026-12-05T09:00:00"},
                              5: {"errors": 30, "retries": 5, "removed": 0, "last": "2026-12-05T09:50:00"}},
                  "unmapped": 0, "recent": 12, "recent_last": "2026-12-05T09:59:00"}
        d = usbdisks.build_docks({DOCK: chain()}, [disk(4, "H"), disk(5, "I")], self.ports("high"), events)[0]
        f = {x["code"]: x for x in d["findings"]}
        self.assertEqual(f["unstable_now"]["count"], 12)
        self.assertEqual(f["disk_errors"]["count"], 37)
        self.assertEqual((f["disk_hotspot"]["disk"], f["disk_hotspot"]["letter"]), (5, "I"))


class BenchAndArchiveTests(TempCase):
    @unittest.skipUnless(winapi.IS_WINDOWS, "Windows only")
    def test_speed_test_cleans_up(self):
        root = os.path.splitdrive(self.tmp)[0] + "\\"
        r = bench.test_drive(root, 16)
        if r["error"] == "not enough free space":
            self.skipTest("drive almost full")
        self.assertIsNone(r["error"], r)
        self.assertGreater(r["write_mbs"], 0)
        self.assertGreater(r["read_mbs"], 0)
        self.assertFalse([f for f in os.listdir(root) if f.startswith("SpaceSweep-speedtest")])

    def test_check_archive_skips_ntfs_requirement_but_not_same_drive(self):
        src = self.p("data")
        os.makedirs(src)
        with self.assertRaises(ValueError):
            mover.check(src, self.p("elsewhere"), link=False)

    @unittest.skipUnless(os.environ.get("SPACESWEEP_TEST_MOVE_DRIVE"), "set SPACESWEEP_TEST_MOVE_DRIVE=X:\\ to test a real move")
    def test_archive_move_leaves_no_link(self):
        src = self.p("archive-me")
        os.makedirs(os.path.join(src, "sub"))
        with open(os.path.join(src, "sub", "a.txt"), "w") as f:
            f.write("hola")
        dest = os.path.join(os.environ["SPACESWEEP_TEST_MOVE_DRIVE"], "SpaceSweep-test")
        res = mover.move(None, src, dest, link=False)
        try:
            self.assertFalse(os.path.lexists(src))
            self.assertFalse(res["link"])
            with open(os.path.join(res["target"], "sub", "a.txt")) as f:
                self.assertEqual(f.read(), "hola")
        finally:
            import shutil
            shutil.rmtree(dest, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
