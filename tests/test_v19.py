"""v1.9.0: big-folder finder, grouped archiving of old versions, archive-mode verdicts."""

import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

from spacesweep import candidates, fsutil, mover, movesafety
from spacesweep.jobs import Job

from .test_core import TempCase, write
from .test_movesafety import DOCK, HDD, SSD, info, keys

DAY = 86400


class Finder(TempCase):
    def find(self, days=40, min_size=1000, ignored=lambda p: False, **kw):
        """Creation dates can't be faked, so look from `days` in the future."""
        top = candidates.walk(self.p("home"))
        docs = self.p("home", "Documents")
        with mock.patch.object(candidates, "BIG_FILE", 1000):
            items = candidates.classify(top, [self.p("home"), docs], time.time() + days * DAY, min_size, ignored, personal=[docs])
        return {os.path.relpath(c["path"], self.p("home")).replace("\\", "/"): c for c in items}

    def doc(self, *parts, size=2000):
        return write(self.p("home", "Documents", *parts), b"x" * size)

    def test_cold_folder_but_never_documents_itself(self):
        self.doc("roms", "a.bin")
        self.assertEqual({k: c["kind"] for k, c in self.find().items()}, {"Documents/roms": "archive"})
        self.assertEqual(self.find(days=5), {})  # in use

    def test_active_project_gives_media_but_no_code(self):
        self.doc("game", "build.gradle", size=1)
        self.doc("game", "roms", "a.bin")
        for i in range(30):
            self.doc("game", "src", f"{i}.kt", size=100)
        self.doc("game", "build", "out.bin")
        self.assertEqual(set(self.find()), {"Documents/game/roms"})
        self.assertEqual({k: c["kind"] for k, c in self.find(days=100).items()}, {"Documents/game": "project"})

    def test_git_only_what_it_ignores(self):
        self.doc("repo", ".git", "HEAD", size=1)
        self.doc("repo", "media", "a.bin")
        self.doc("repo", "export", "b.bin")
        self.assertEqual(set(self.find(ignored=lambda p: p.endswith("export"))), {"Documents/repo/export"})

    def test_versions_keep_the_newest_by_number(self):
        for v in ("v0.9.0", "v0.10.0", "v0.2.0", "v1.0.0", "v1.10.0", "v1.9.0"):
            self.doc("apk", v, "app.apk")
        c = self.find(days=0)["Documents/apk"]
        self.assertEqual((c["kind"], c["names"], c["size"]), ("versions", ["v0.2.0", "v0.9.0", "v0.10.0"], 6000))
        self.assertEqual(sorted(c["keep"]), ["v1.0.0", "v1.10.0", "v1.9.0"])

    def test_installed_programs_settings_and_links_stay(self):
        for n in "abc":
            write(self.p("home", "SomeApp", n + ".dll"), b"x" * 1000)
            self.doc("oldtool", n + ".dll", size=1000)
        write(self.p("home", ".tool", "x.bin"), b"x" * 5000)
        self.doc("My Games", "save.bin")
        self.doc("mixed", "My Games", "save.bin")
        self.doc("mixed", "x.bin")
        self.assertEqual(set(self.find()), {"Documents/oldtool"})
        with mock.patch.dict(os.environ, PATH=self.p("home", "Documents", "oldtool")):
            self.assertEqual(self.find(), {})

    def test_destinations(self):
        drives = {d["letter"]: dict(d, fs="NTFS", free=900 << 30) for d in (SSD, HDD, DOCK)}
        c = {"path": r"C:\x\roms", "kind": "archive", "size": 10, "days": 40, "models": 0, "exes": 1, "used_by": []}
        self.assertIn(candidates.destination(c, drives)[0], "HJ")
        self.assertTrue(candidates.destination(c, drives)[1])
        self.assertEqual(candidates.destination(dict(c, kind="ai", models=1, days=2), drives), ("D", True))
        self.assertEqual(candidates.destination(dict(c, exes=9, used_by=["Task"]), drives), ("D", True))
        self.assertFalse(candidates.destination(dict(c, exes=9), drives)[1])
        self.assertFalse(candidates.destination(dict(c, kind="versions"), drives)[1])
        self.assertIsNone(candidates.destination(c, {})[0])

    def test_used_by_matches_whole_folder_names(self):
        refs = [{"name": "T1", "text": r'"C:\u\Docs\Tools\run.py" -x'}, {"name": "T2", "text": r"C:\u\Docs\Tools2\a.exe"},
                {"name": "T3", "text": "python.exe C:/u/docs/tools/b.py"}, {"name": None, "text": None}]
        self.assertEqual(candidates.used_by(r"C:\u\Docs\Tools", refs), ["T1", "T3"])

    def test_last_drops_what_is_gone(self):
        self.doc("roms", "a.bin")
        base = {"kind": "archive", "size": 5}
        fsutil.save_json(candidates.STORE, {"time": time.time(), "drive": "C:\\", "items": [
            dict(base, path=self.p("home", "Documents", "roms")), dict(base, path=self.p("gone"))]})
        self.assertEqual(candidates.last("C:\\")["total"], 5)
        self.assertIsNone(candidates.last("D:\\"))


class ArchiveVerdict(unittest.TestCase):
    def test_only_disk_health_matters(self):
        self.assertEqual(movesafety.assess_archive(info(roles=["runtime"], hot=True), DOCK)[0], "ok")
        level, r = movesafety.assess_archive(info(), dict(DOCK, lost_writes=5, lost_days=1))
        self.assertEqual((level, keys(r)), ("caution", ["lost_writes"]))
        self.assertEqual(movesafety.assess_archive(info(), dict(DOCK, repair_requests=1))[0], "block")
        self.assertEqual(movesafety.assess_archive(info(running=["a.exe"]), SSD)[0], "block")
        self.assertEqual(movesafety.assess_archive(info(on_path=["x"]), SSD)[0], "block")


@unittest.skipUnless(os.environ.get("SPACESWEEP_TEST_MOVE_DRIVE"), "set SPACESWEEP_TEST_MOVE_DRIVE=J:\\ to test a real move")
class ArchiveVersions(TempCase):
    def setUp(self):
        super().setUp()
        self.dest = tempfile.mkdtemp(prefix="spacesweep-movetest-", dir=os.environ["SPACESWEEP_TEST_MOVE_DRIVE"])
        self.addCleanup(shutil.rmtree, self.dest, True)
        movesafety._cache.clear()
        self.apk = self.p("APK")
        for v in ("v1.0", "v1.1", "v1.2"):
            write(os.path.join(self.apk, v, "app.apk"), v.encode() * 100)

    def test_round_trip(self):
        res = mover.archive_versions(Job("t"), self.apk, ["v1.0", "v1.1"], self.dest)
        self.assertEqual(os.listdir(self.apk), ["v1.2"])
        self.assertEqual(sorted(os.listdir(res["target"])), ["v1.0", "v1.1"])
        m = mover.list_moves()[0]
        self.assertEqual((m["parent"], m["count"], m["link"]), (self.apk, 2, False))
        with self.assertRaises(ValueError):  # one group at a time
            mover.archive_versions(Job("t"), self.apk, ["v1.2"], self.dest)
        mover.free_original(Job("t"), m["src"])
        self.assertEqual(mover.restore(Job("t"), m["src"])["src"], self.apk)
        self.assertEqual(sorted(os.listdir(self.apk)), ["v1.0", "v1.1", "v1.2"])
        self.assertFalse(os.path.exists(m["src"]))

    def test_failure_puts_everything_back(self):
        with mock.patch.object(mover, "_copy_tree", side_effect=OSError("disk gone")), self.assertRaises(OSError):
            mover.archive_versions(Job("t"), self.apk, ["v1.0", "v1.1"], self.dest)
        self.assertEqual(sorted(os.listdir(self.apk)), ["v1.0", "v1.1", "v1.2"])
        self.assertEqual(os.listdir(self.dest), [])
        with self.assertRaises(ValueError):
            mover.archive_versions(Job("t"), self.apk, ["..\\x"], self.dest)
