import os
import shutil
import tempfile
import unittest

from spacesweep import background, fsutil, mover, movesafety
from spacesweep.jobs import Job

from .test_core import TempCase, write

SSD = {"letter": "D", "usb": False, "media": "ssd", "remounts": 0, "repair_requests": 0, "dirty": False}
HDD = dict(SSD, letter="J", media="hdd")
DOCK = {"letter": "H", "usb": True, "media": "unknown", "remounts": 0, "repair_requests": 0, "dirty": False}


def info(**kw):
    base = {"src": r"C:\Users\u\.thing", "app": "Thing", "roles": ["data"], "hot": False, "config": [], "on_path": [],
            "running": [], "safer": [], "prefer": None, "smoke": [], "used_days": 30}
    base.update(kw)
    return base


def keys(reasons):
    return [r["key"] for r in reasons]


class Verdicts(unittest.TestCase):
    def test_data_is_fine_inside_caution_on_dock(self):
        self.assertEqual(movesafety.assess(info(), SSD)[0], "ok")
        level, r = movesafety.assess(info(), DOCK)
        self.assertEqual(level, "caution")
        self.assertIn("usb_data", keys(r))

    def test_programs_or_settings_on_dock_need_ok(self):
        level, r = movesafety.assess(info(roles=["runtime"], on_path=[r"C:\Users\u\.thing\bin"]), DOCK)
        self.assertEqual(level, "danger")
        self.assertIn("usb_runtime", keys(r))
        level, r = movesafety.assess(info(roles=["config"], config=["settings.toml"]), DOCK)
        self.assertEqual(level, "danger")
        self.assertIn("usb_config", keys(r))
        self.assertEqual(movesafety.assess(info(roles=["cache"], hot=True), DOCK)[0], "danger")  # builds fail with the dock off

    def test_flaky_or_flagged_disks(self):
        flaky = dict(DOCK, remounts=18)
        self.assertEqual(movesafety.assess(info(roles=["runtime"]), flaky)[0], "block")
        self.assertEqual(movesafety.assess(info(), flaky)[0], "caution")
        self.assertEqual(movesafety.assess(info(), dict(DOCK, repair_requests=1))[0], "block")
        self.assertEqual(movesafety.assess(info(), dict(SSD, dirty=True))[0], "block")

    def test_open_programs_block(self):
        self.assertEqual(movesafety.assess(info(running=["cargo.exe"]), SSD)[0], "block")

    def test_slow_and_hints(self):
        level, r = movesafety.assess(info(roles=["cache"], hot=True, safer=[r"C:\x\caches"],
                                          smoke=[[r"C:\b\cargo.exe", "--version"]]), HDD)
        self.assertEqual(level, "caution")
        self.assertEqual(keys(r), ["slow", "safer", "smoke"])
        self.assertIn("cargo.exe --version", r[-1]["es"])

    def test_rank_prefers_internal_ssd(self):
        self.assertEqual(sorted([DOCK, HDD, SSD], key=movesafety.rank)[0]["letter"], "D")
        self.assertEqual(sorted([DOCK, HDD], key=movesafety.rank)[0]["letter"], "J")


class Inspect(TempCase):
    def test_generic_folder_roles(self):
        root = self.p("tool")
        write(os.path.join(root, "bin", "a.exe"), b"x")
        write(os.path.join(root, "bin", "b.dll"), b"x")
        write(os.path.join(root, "bin", "c.dll"), b"x")
        write(os.path.join(root, "settings.json"), b"{}")
        movesafety._cache.clear()
        res = movesafety.inspect(root)
        self.assertEqual(set(res["roles"]), {"runtime", "config"})
        self.assertEqual(res["config"], ["settings.json"])
        self.assertEqual(res["used_days"], 0)

    def test_sample_and_digest(self):
        root = self.p("s")
        for i in range(40):
            write(os.path.join(root, f"f{i}.bin"), bytes([i]) * (i + 1))
        rels = movesafety.sample_files(root, n=10, seed=1)
        self.assertEqual(len(rels), 10)
        self.assertIn("f39.bin", rels)  # largest first
        self.assertEqual(movesafety.digests(root, rels), movesafety.digests(root, rels))


class MovedNotice(unittest.TestCase):
    def test_warns_once_per_missing_drive(self):
        mon = background.Monitor()
        moves = [{"src": r"C:\u\.cargo\registry", "target": r"H:\SpaceSweep\registry", "link": True, "target_ok": False, "app": "Rust (cargo)"},
                 {"src": r"C:\u\.gradle\caches", "target": r"H:\SpaceSweep\caches", "link": True, "target_ok": False, "app": "Gradle"},
                 {"src": r"C:\u\models", "target": r"D:\SpaceSweep\models", "link": True, "target_ok": True}]
        out = mon.moved_step(moves, 1000)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["key"], "H:")
        self.assertIn("Gradle", out[0]["title"])
        self.assertEqual(mon.moved_step(moves, 1100), [])  # cooldown


@unittest.skipUnless(os.environ.get("SPACESWEEP_TEST_MOVE_DRIVE"), "set SPACESWEEP_TEST_MOVE_DRIVE=D: to test a real move")
class RealMove(TempCase):
    def _dest(self):
        d = tempfile.mkdtemp(prefix="spacesweep-movetest-", dir=os.environ["SPACESWEEP_TEST_MOVE_DRIVE"])
        self.addCleanup(shutil.rmtree, d, True)
        return d

    def test_rolls_back_when_the_app_breaks(self):
        src = self.p("tool")
        write(os.path.join(src, "data.bin"), b"d" * 5000)
        calls = []

        def fake_smoke(cmds):
            calls.append(len(cmds))
            return [{"cmd": "tool --version", "ok": len(calls) == 1, "output": ""} for _ in cmds]

        orig = (movesafety.run_smoke, movesafety.smoke_commands)
        movesafety.run_smoke, movesafety.smoke_commands = fake_smoke, lambda s: [["tool.exe", "--version"]]
        movesafety._cache.clear()
        try:
            dest = self._dest()
            with self.assertRaises(ValueError) as ctx:
                mover.move(Job("t"), src, dest)
            self.assertIn("deshizo", str(ctx.exception))
        finally:
            movesafety.run_smoke, movesafety.smoke_commands = orig
        self.assertFalse(fsutil.is_link_path(src))
        self.assertEqual(fsutil.dir_size(src)[:2], (5000, 1))
        self.assertFalse(os.path.exists(src + mover.OLD_SUFFIX))
        self.assertEqual(os.listdir(dest), [])
        self.assertEqual(mover.list_moves(), [])

    def test_good_move_records_checks(self):
        src = self.p("models")
        write(os.path.join(src, "m.gguf"), b"m" * 8000)
        movesafety._cache.clear()
        res = mover.move(Job("t"), src, self._dest())
        self.assertTrue(fsutil.is_link_path(src))
        self.assertEqual(res["checked"], 1)
        mover.restore(Job("t"), src)
        self.assertFalse(fsutil.is_link_path(src))
