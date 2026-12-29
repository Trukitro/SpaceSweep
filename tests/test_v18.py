"""v1.8.0: whole-folder Temp cleanup, fully verified moves that keep the original, lost writes and disk tiers."""

import os
import shutil
import tempfile
import time
import unittest
from datetime import datetime
from unittest import mock

from spacesweep import bench, cleanup, fsutil, mover, movesafety
from spacesweep.jobs import Job

from .test_core import TempCase, write
from .test_movesafety import DOCK, HDD, SSD, info, keys

LATER = 20 * 86400  # creation dates can't be faked, so the tests look from the future


class StaleUnits(TempCase):
    def units(self, days=3, **kw):
        return {os.path.basename(u[0]): u[1:] for u in fsutil.stale_units(self.p("t"), days, now=time.time() + LATER, **kw)}

    def test_folder_is_all_or_nothing(self):
        write(self.p("t", "old", "a.bin"), b"a" * 10)
        write(self.p("t", "loose.tmp"), b"b" * 5)
        write(self.p("t", "busy", "old.bin"), b"c")
        fresh = write(self.p("t", "busy", "deep", "new.bin"), b"d")
        soon = time.time() + LATER - 3600
        os.utime(fresh, (soon, soon))
        self.assertEqual(self.units(), {"old": (10, 1), "loose.tmp": (5, 1)})

    def test_git_and_skipped_names_stay(self):
        write(self.p("t", "clone", "sub", ".git", "HEAD"))
        write(self.p("t", "worktree", ".git"), b"gitdir: x")
        write(self.p("t", "claude", "s", "x.txt"))
        write(self.p("t", "junk", "x.txt"))
        self.assertEqual(set(self.units(skip=("claude",))), {"junk"})

    def test_just_unpacked_files_with_old_dates_stay(self):
        write(self.p("t", "setup", "x.dll"), age_days=400)
        self.assertEqual(fsutil.stale_units(self.p("t"), 3), [])

    @unittest.skipUnless(os.name == "nt", "Windows locking")
    def test_folder_in_use_is_left_whole(self):
        write(self.p("t", "app", "free.txt"))
        with open(write(self.p("t", "app", "open.txt")), "rb"):
            self.assertEqual(fsutil.delete_unit(self.p("t", "app")), (0, 0, 1))
        self.assertEqual(sorted(os.listdir(self.p("t", "app"))), ["free.txt", "open.txt"])
        self.assertEqual(fsutil.delete_unit(self.p("t", "app"))[1], 2)
        self.assertEqual(os.listdir(self.p("t")), [])

    def test_clean_uses_units_and_sessions_are_not_safe(self):
        rules = {r["id"]: r for r in cleanup.RULES}
        self.assertEqual(rules["ai_sessions"]["group"], "review")
        self.assertTrue(rules["user_temp"]["units"] and rules["win_temp"]["units"])
        temp = self.p("temp")
        write(os.path.join(temp, "junk", "a"), b"12345")
        write(os.path.join(temp, "claude", "s", "one", "video.avi"), b"v" * 7)
        write(os.path.join(temp, "claude", "s", "two", "lv", ".git", "HEAD"))
        drive = os.path.splitdrive(temp)[0] + "\\"
        real = fsutil.stale_units
        ahead = lambda root, days, job=None, skip=(), now=None: real(root, days, job, skip, time.time() + LATER)
        with mock.patch.object(cleanup, "TEMP", temp), mock.patch.object(fsutil, "stale_units", ahead), \
                mock.patch.dict(rules["user_temp"], paths=[temp]), \
                mock.patch.dict(rules["ai_sessions"], paths=[os.path.join(temp, "claude")]):
            self.assertEqual(cleanup._measure(rules["user_temp"], drive, Job("t"))["size"], 5)
            self.assertEqual(cleanup.clean(Job("t"), ["user_temp"], drive)["items"][0]["freed"], 5)
            self.assertTrue(os.path.exists(os.path.join(temp, "claude", "s", "one", "video.avi")))
            self.assertEqual(cleanup.clean(Job("t"), ["ai_sessions"], drive)["items"][0]["freed"], 7)
        self.assertEqual(os.listdir(os.path.join(temp, "claude", "s")), ["two"])


class DiskHealth(unittest.TestCase):
    def test_parse_lost(self):
        rows = [{"time": "2026-12-21T10:00:00", "msg": "{Delayed Write Failed} Windows was unable to save all the data for the file H:\\x."},
                {"time": "2026-12-19T10:00:00", "msg": "The system failed to flush data. VolumeId: H:, DeviceName: \\Device\\HarddiskVolume9"},
                {"time": "2026-12-21T10:00:00", "msg": "\\Device\\HarddiskVolume12"}, {"msg": None}]
        self.assertEqual(movesafety.parse_lost(rows, datetime(2026, 12, 29, 12)), {"H": {"lost_writes": 2, "lost_days": 8}})

    def test_verdicts(self):
        old = dict(DOCK, lost_writes=30, lost_days=8)
        level, r = movesafety.assess(info(), old)
        self.assertEqual(level, "caution")
        self.assertIn("lost_writes", keys(r))
        self.assertEqual(movesafety.assess(info(), dict(old, lost_days=2))[0], "danger")
        self.assertEqual(movesafety.assess(info(roles=["runtime"]), dict(HDD, lost_writes=1, lost_days=20))[0], "block")

    def test_best_drive_by_use(self):
        drives = {d["letter"]: dict(d, fs="NTFS", free=f) for d, f in ((SSD, 200 << 30), (HDD, 300 << 30), (DOCK, 800 << 30))}
        self.assertEqual(movesafety.best_drive(info(used_days=60, size=1), drives), "H")           # archive
        self.assertEqual(movesafety.best_drive(info(used_days=60, size=1, models=2), drives), "D")  # AI models
        self.assertEqual(movesafety.best_drive(info(used_days=1, size=1), drives), "D")
        drives["H"].update(lost_writes=3, lost_days=1)
        self.assertEqual(movesafety.best_drive(info(used_days=60, size=1), drives), "J")
        self.assertIsNone(movesafety.best_drive(info(size=900 << 30), drives))

    def test_hints(self):
        self.assertIn("slow_ai", keys(movesafety.assess(info(models=1, used_days=1), HDD)[1]))
        level, r = movesafety.assess(info(used_days=90), SSD)
        self.assertEqual((level, keys(r)), ("ok", ["cold"]))


class UncachedHash(TempCase):
    def test_sizes_around_the_block(self):
        import hashlib
        for n in (0, 1, 4096, bench.BLOCK - 1, bench.BLOCK, bench.BLOCK + 513):
            data = os.urandom(n)
            p = write(self.p("f.bin"), data)
            self.assertEqual(bench.hash_uncached(p), hashlib.blake2b(data, digest_size=16).hexdigest(), n)


@unittest.skipUnless(os.environ.get("SPACESWEEP_TEST_MOVE_DRIVE"), "set SPACESWEEP_TEST_MOVE_DRIVE=J:\\ to test a real move")
class KeptOriginal(TempCase):
    def setUp(self):
        super().setUp()
        self.dest = tempfile.mkdtemp(prefix="spacesweep-movetest-", dir=os.environ["SPACESWEEP_TEST_MOVE_DRIVE"])
        self.addCleanup(shutil.rmtree, self.dest, True)
        movesafety._cache.clear()
        self.src = self.p("roms")
        write(os.path.join(self.src, "a.bin"), b"a" * 9000)
        write(os.path.join(self.src, "sub", "b.bin"), b"b" * 10)

    def move(self, **kw):
        return mover.move(Job("t"), self.src, self.dest, **kw)

    def test_instant_undo(self):
        res = self.move()
        self.assertEqual(res["checked"], 2)
        m = mover.list_moves()[0]
        self.assertTrue(m["old_ok"] and not m["old_ready"])
        self.assertTrue(mover.restore(Job("t"), self.src)["from_original"])
        self.assertEqual(fsutil.dir_size(self.src)[:2], (9010, 2))
        self.assertFalse(os.path.exists(res["target"]))
        self.assertEqual(mover.list_moves(), [])

    def test_changed_copy_wins_on_restore(self):
        self.move()
        write(os.path.join(self.src, "new.bin"), b"n")  # through the link
        res = mover.restore(Job("t"), self.src)
        self.assertFalse(res["from_original"])
        self.assertTrue(os.path.exists(os.path.join(self.src, "new.bin")))
        self.assertTrue(os.path.isdir(res["old"]))

    def test_damaged_copy_keeps_the_original(self):
        res = self.move()
        f = os.path.join(res["target"], "a.bin")
        st = os.stat(f)
        with open(f, "r+b") as fh:
            fh.write(b"X")
        os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns))  # same size and date: only the content differs
        with self.assertRaises(ValueError):
            mover.free_original(Job("t"), self.src)
        self.assertEqual(fsutil.dir_size(res["old"])[:2], (9010, 2))

    def test_missing_copy(self):
        res = self.move()
        shutil.rmtree(res["target"])
        with self.assertRaises(ValueError):
            mover.free_original(Job("t"), self.src)
        self.assertTrue(mover.restore(Job("t"), self.src)["copy_missing"])
        self.assertEqual(fsutil.dir_size(self.src)[:2], (9010, 2))

    def test_bad_copy_or_change_during_copy_aborts(self):
        real = mover._copy_tree

        def corrupt(src, dst, job, total):
            real(src, dst, job, total)
            with open(os.path.join(dst, "a.bin"), "r+b") as fh:
                fh.write(b"X")

        def touched(src, dst, job, total):
            real(src, dst, job, total)
            with open(os.path.join(src, "a.bin"), "ab") as fh:
                fh.write(b"more")
        for fake in (corrupt, touched):
            with mock.patch.object(mover, "_copy_tree", fake), self.assertRaises(OSError):
                self.move()
            self.assertFalse(fsutil.is_link_path(self.src))
            self.assertEqual(os.listdir(self.dest), [])

    def test_archive_then_free(self):
        res = self.move(link=False)
        self.assertFalse(os.path.exists(self.src))
        self.assertEqual(mover.free_original(Job("t"), self.src)["freed"], 9010)
        self.assertFalse(os.path.exists(res["old"]))
        self.assertEqual(len(mover.list_moves()), 1)
