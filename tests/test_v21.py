"""v2.1.0: moving a big folder from simple mode. Anything that would need explaining must be left out."""

import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

from spacesweep import candidates, fsutil, mover, movesafety, simplemove
from spacesweep.api import Api
from spacesweep.jobs import Job

from .test_core import TempCase, write

GB = 1024 ** 3
GOOD = {"letter": "D", "usb": False, "bus": "SATA", "media": "hdd", "fs": "NTFS", "free": 500 * GB, "known": True, "dirty": False,
        "remounts": 0, "repair_requests": 0, "lost_writes": 0, "lost_days": None}


class Disks(unittest.TestCase):
    def test_only_internal_disks_with_a_clean_record(self):
        self.assertEqual(list(simplemove.safe_drives({"D": GOOD})), ["D"])
        for bad in ({"usb": True}, {"bus": "USB"}, {"bus": ""}, {"bus": "File Backed Virtual"}, {"fs": "exFAT"}, {"fs": None}, {"dirty": True},
                    {"remounts": 1}, {"repair_requests": 1}, {"lost_writes": 1}, {"known": False}):
            self.assertEqual(simplemove.safe_drives({"D": {**GOOD, **bad}}), {}, bad)
        self.assertEqual(simplemove.safe_drives({"C": {**GOOD, "letter": "C"}}), {})

    def test_unreadable_record_is_not_a_clean_one(self):
        from spacesweep import usbdisks
        vol = [{"letter": "D", "number": 1, "bus": "SATA", "fs": "NTFS", "free": 5}]
        for ntfs, lost, known in (([], [], True), (None, [], False), ([], None, False)):
            with mock.patch.object(usbdisks, "_ps", side_effect=[vol, [], ntfs, lost]):
                self.assertEqual(movesafety.drives()["D"]["known"], known)


class Proposals(TempCase):
    def setUp(self):
        super().setUp()
        movesafety._cache.clear()
        self.items, self.drives, self.refs = [], {"D": dict(GOOD)}, True

    def folder(self, name, kind="archive", size=5 * GB, used_by=(), extra=()):
        write(self.p(name, "a.bin"), b"x" * 50, age_days=90)
        for n in extra:
            write(self.p(name, n), b"x", age_days=90)
        self.items.append({"path": self.p(name), "kind": kind, "size": size, "files": 1, "exes": 0, "models": 0, "days": 90, "used_by": list(used_by)})
        return self.p(name)

    def world(self):
        res = {"time": time.time(), "drive": "C:\\", "items": self.items, "refs_ok": self.refs}
        fsutil.save_json(candidates.STORE, res)
        return mock.patch.multiple(simplemove, movesafety=mock.Mock(wraps=movesafety, drives=lambda *a: self.drives),
                                   candidates=mock.Mock(wraps=candidates, find=lambda *a: res))

    def propose(self):
        with self.world():
            r = simplemove.propose(Job("t"))
        return [os.path.basename(i["path"]) for i in r["items"]], r["why"]

    def test_only_what_needs_no_explaining(self):
        self.folder("videos")
        self.folder("settings", extra=["config.json"])
        self.folder("small", size=GB // 2)
        self.folder("old builds", kind="versions")
        self.folder("code", kind="project")
        self.folder("scripts", used_by=["A task"])
        self.folder("huge", size=490 * GB)  # would fill the other disk
        tool = self.folder("tool")
        with mock.patch.dict(os.environ, PATH=tool):
            self.assertEqual(self.propose(), (["videos", "settings"], None))

    def test_untouched_folders_leave_the_ssd_free(self):
        self.folder("old games", extra=["a.exe", "b.dll", "c.dll"])
        self.drives = {"D": {**GOOD, "media": "ssd", "free": 900 * GB}, "E": {**GOOD, "letter": "E"}}
        with self.world():
            self.assertEqual(simplemove.propose(Job("t"))["items"][0]["dest"], "E")

    def test_says_why_there_is_nothing(self):
        self.folder("videos")
        self.refs = False
        self.assertEqual(self.propose(), ([], "refs"))
        self.refs, self.drives = True, {"D": {**GOOD, "usb": True}}
        self.assertEqual(self.propose(), ([], "disk"))
        self.drives, self.items = {"D": GOOD}, []
        self.assertEqual(self.propose(), ([], "none"))

    def test_run_checks_again(self):
        ok, scripts = self.folder("videos"), self.folder("scripts", used_by=["A task"])
        other = self.p("not listed")
        write(os.path.join(other, "a.bin"), b"x")
        with self.world(), mock.patch.object(mover, "move") as move, mock.patch.object(simplemove, "_leave_note"):
            for path in (scripts, other):
                with self.assertRaises(ValueError):
                    simplemove.run(Job("t"), path)
            self.drives = {"D": {**GOOD, "lost_writes": 3, "lost_days": 1}}  # the disk failed since the search
            with self.assertRaises(ValueError):
                simplemove.run(Job("t"), ok)
            self.drives = {"D": GOOD}
            with mock.patch.object(simplemove, "pending", lambda: [1]), self.assertRaises(ValueError):
                simplemove.run(Job("t"), ok)
            move.assert_not_called()
            simplemove.run(Job("t"), ok)
            self.assertEqual((move.call_args.args[2], move.call_args.kwargs), ("D:\\SpaceSweep", {"link": True, "only": simplemove.FINE}))

    def test_mover_stops_at_any_other_remark(self):
        src = self.folder("videos")
        verdict = {"level": "caution", "reasons": [movesafety._r("lost_writes", "no", "no")], "info": {}, "drive": {}}
        with mock.patch.object(mover, "check", lambda *a: (50, 1, "D:\\x")), mock.patch.object(mover, "safety", lambda *a: verdict), \
                mock.patch.object(mover, "_verified_copy") as copy, self.assertRaises(ValueError):
            mover.move(Job("t"), src, "D:\\SpaceSweep", only=simplemove.FINE)
        copy.assert_not_called()


@unittest.skipUnless(os.environ.get("SPACESWEEP_TEST_MOVE_DRIVE"), "set SPACESWEEP_TEST_MOVE_DRIVE=J:\\ to test a real move")
class RealMove(Proposals):
    def test_move_look_free_and_bring_back(self):
        letter = os.environ["SPACESWEEP_TEST_MOVE_DRIVE"][0].upper()
        dest = tempfile.mkdtemp(prefix="spacesweep-movetest-", dir=letter + ":\\")
        self.addCleanup(shutil.rmtree, dest, True)
        self.drives = {letter: {**GOOD, "letter": letter}}
        src = self.folder("videos")
        with self.world(), mock.patch.object(simplemove, "FOLDER", os.path.basename(dest)), \
                mock.patch.object(mover, "safety", lambda s, d, j, link: {"level": "ok", "reasons": [], "info": {}, "drive": {}}):
            api = Api()
            job = api.simple_move_run(src)
            while (j := api.job(job))["status"] in ("queued", "running"):
                time.sleep(0.05)
            self.assertEqual(j["status"], "done", j.get("error"))
        p = api.simple_move_pending()
        self.assertEqual((len(p), p[0]["src"], p[0]["linked"], p[0]["target_ok"]), (1, src, True, True))
        self.assertTrue(os.path.isfile(os.path.join(dest, simplemove.NOTE)))
        self.assertTrue(os.path.isfile(os.path.join(src, "a.bin")))  # same path as always
        mover.free_original(Job("t"), src)
        self.assertEqual(simplemove.pending(), [])
        e = api.activity_list()["entries"][-1]
        self.assertTrue(e["can_undo"])  # even with the original gone
        from spacesweep import activity
        activity.undo(Job("t"), e["id"])
        self.assertFalse(fsutil.is_link_path(src))
        self.assertTrue(os.path.isfile(os.path.join(src, "a.bin")))


if __name__ == "__main__":
    unittest.main()
