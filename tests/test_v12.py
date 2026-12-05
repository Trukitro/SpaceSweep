"""v1.2.0: background monitor rules, settings, start with Windows."""

import os
import unittest
from collections import namedtuple

from spacesweep import background, winapi

from .test_core import TempCase

Usage = namedtuple("Usage", "total used free")
GB = 1024 ** 3


def dock(speed="high", ss=True, did="USB\\VID_152D&PID_1561\\X"):
    return {"id": did, "vid": "152D", "pid": "1561", "bridge": "JMicron", "speed": speed, "ss_capable": ss}


class MonitorRuleTests(TempCase):
    def test_usb2_once_per_cooldown(self):
        m = background.Monitor()
        first = m.usb_step([dock()], 1000)
        self.assertEqual([n["kind"] for n in first], ["usb2"])
        self.assertEqual(first[0]["page"], "usb")
        self.assertEqual(m.usb_step([dock()], 1010), [])
        self.assertEqual([n["kind"] for n in m.usb_step([dock()], 1000 + 3601)], ["usb2"])

    def test_cooldowns_survive_restart(self):
        m = background.Monitor()
        m.usb_step([dock()], 1000)
        again = background.Monitor(m.last)
        self.assertEqual(again.usb_step([dock()], 1100), [])

    def test_usb3_and_usb2_only_devices_are_quiet(self):
        m = background.Monitor()
        self.assertEqual(m.usb_step([dock("super")], 1000), [])
        self.assertEqual(m.usb_step([dock("high", ss=False, did="other")], 1000), [])

    def test_flapping_dock(self):
        m = background.Monitor()
        now = 1000
        kinds = []
        for _ in range(3):
            kinds += [n["kind"] for n in m.usb_step([dock("super")], now)]
            kinds += [n["kind"] for n in m.usb_step([], now + 5)]
            now += 60
        kinds += [n["kind"] for n in m.usb_step([dock("super")], now)]
        self.assertEqual(kinds, ["unstable"])

    def test_slow_reconnects_are_not_flapping(self):
        m = background.Monitor()
        now, kinds = 1000, []
        for _ in range(4):
            kinds += [n["kind"] for n in m.usb_step([dock("super")], now)]
            kinds += [n["kind"] for n in m.usb_step([], now + 5)]
            now += 700
        self.assertEqual(kinds, [])

    def test_disk_errors(self):
        m = background.Monitor()
        quiet = {"by_disk": {6: {"errors": 1, "retries": 0, "removed": 0, "last": None}}, "unmapped": 0}
        self.assertEqual(m.events_step(quiet, 1000), [])
        loud = {"by_disk": {6: {"errors": 4, "retries": 1, "removed": 0, "last": None}}, "unmapped": 2}
        out = m.events_step(loud, 1000)
        self.assertEqual(len(out), 1)
        self.assertIn("7", out[0]["body"])
        self.assertEqual(m.events_step(loud, 1500), [])

    def test_low_space(self):
        m = background.Monitor()
        s = {"space_gb": 5, "space_percent": 10}
        self.assertEqual(m.space_step("C:\\", Usage(500 * GB, 400 * GB, 100 * GB), s, 0), [])
        low = m.space_step("C:\\", Usage(500 * GB, 499 * GB, GB), s, 0)
        self.assertEqual((low[0]["kind"], low[0]["page"]), ("space", "cleanup"))
        self.assertEqual(m.space_step("C:\\", Usage(500 * GB, 499 * GB, GB), s, 3600), [])


class BackgroundSettingsTests(TempCase):
    def test_defaults_and_validation(self):
        s = background.get_settings()
        self.assertTrue(s["tray"])
        s = background.save_settings({"tray": False, "space_gb": 9999, "bogus": 1})
        self.assertFalse(s["tray"])
        self.assertEqual(s["space_gb"], 500)
        self.assertNotIn("bogus", s)

    def test_startup_command_starts_in_tray(self):
        self.assertTrue(background.startup_command().endswith("--tray"))

    @unittest.skipUnless(winapi.IS_WINDOWS and os.environ.get("SPACESWEEP_TEST_REGISTRY"),
                         "set SPACESWEEP_TEST_REGISTRY=1 to write a test value under HKCU Run")
    def test_startup_registry_roundtrip(self):
        name = "SpaceSweep-test"
        try:
            self.assertTrue(background.set_startup(True, name, '"x.exe" --tray'))
            self.assertTrue(background.startup_enabled(name))
        finally:
            self.assertFalse(background.set_startup(False, name))


class StuckDriveTests(unittest.TestCase):
    def test_a_hung_drive_never_blocks_the_list(self):
        import threading
        import time
        release = threading.Event()
        real = winapi._probe

        def probe(letter, root, system_drive, out):
            if letter == "Z":
                release.wait(30)  # like a USB disk that stopped answering
                return
            real(letter, root, system_drive, out)

        orig_k32 = getattr(winapi, "_kernel32", None)
        old_mask = orig_k32.GetLogicalDrives if winapi.IS_WINDOWS else None
        try:
            winapi._probe = probe
            if winapi.IS_WINDOWS:
                real_mask = old_mask()
                winapi._kernel32 = type("K", (), {"GetLogicalDrives": staticmethod(lambda: real_mask | (1 << 25)),
                                                  "GetDriveTypeW": winapi._kernel32.GetDriveTypeW,
                                                  "GetVolumeInformationW": winapi._kernel32.GetVolumeInformationW})()
            t0 = time.monotonic()
            drives = winapi.list_drives(include_stuck=True)
            self.assertLess(time.monotonic() - t0, winapi.PROBE_TIMEOUT + 2)
            if winapi.IS_WINDOWS:
                self.assertTrue(any(d["letter"] == "Z" and d.get("stuck") for d in drives))
                self.assertFalse(any(d["letter"] == "Z" for d in winapi.list_drives()))
        finally:
            release.set()
            winapi._probe = real
            if winapi.IS_WINDOWS:
                winapi._kernel32 = orig_k32


class DiskGuardTests(TempCase):
    def test_interface_path_to_instance(self):
        from spacesweep import diskguard
        path = r"\\?\usbstor#disk&ven_sabrent&prod__disk02&rev_0103#db98765432146&2#{53f56307-b6bf-11d0-94f2-00a0c91efb8b}"
        self.assertEqual(diskguard.interface_to_instance(path), r"USBSTOR\DISK&VEN_SABRENT&PROD__DISK02&REV_0103\DB98765432146&2")

    def test_instance_ids_cannot_inject_commands(self):
        from spacesweep import diskguard
        self.assertTrue(diskguard.valid_instance(r"USBSTOR\DISK&VEN_X&PROD_Y\123&2"))
        for bad in ("", "x' ; Remove-Item C:\\ -Recurse; '", 'a" b', "a b", "x" * 500):
            self.assertFalse(diskguard.valid_instance(bad), bad)
            with self.assertRaises(ValueError):
                diskguard.disable(bad)

    def test_disable_and_enable_keep_the_list(self):
        from spacesweep import diskguard
        calls, codes = [], [0, 3010, 1223, 0]
        real = diskguard._pnputil
        diskguard._pnputil = lambda action, inst: calls.append((action, inst)) or codes.pop(0)
        try:
            inst = r"USBSTOR\DISK&VEN_X\1&2"
            res = diskguard.disable(inst, {"letter": "I", "name": "Disk 2", "size": 500, "junk": 1})
            self.assertEqual(res, {"ok": True, "reboot": False})
            self.assertEqual(diskguard.disabled_list()[0]["letter"], "I")
            self.assertNotIn("junk", diskguard.disabled_list()[0])
            self.assertTrue(diskguard.disable(inst.lower(), {"letter": "I"})["reboot"])
            self.assertEqual(len(diskguard.disabled_list()), 1)  # same disk twice: one entry
            self.assertEqual(diskguard.enable(inst)["error"], "cancelled")  # UAC refused: still listed
            self.assertEqual(len(diskguard.disabled_list()), 1)
            self.assertTrue(diskguard.enable(inst)["ok"])
            self.assertEqual(diskguard.disabled_list(), [])
            self.assertEqual((calls[0][0], calls[-1][0]), ("/disable-device", "/enable-device"))
        finally:
            diskguard._pnputil = real

    def test_system_drive_is_refused(self):
        from spacesweep import diskguard
        if winapi.IS_WINDOWS:
            self.assertEqual(diskguard.disk_for_letter(os.environ.get("SystemDrive", "C:")), {"error": "system"})
        self.assertEqual(diskguard.disk_for_letter("??")["error"], "not_found")


if __name__ == "__main__":
    unittest.main()
