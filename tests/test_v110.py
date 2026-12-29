"""v1.10.0: activity log with undo, proposal cards, and every cleanup rule against a make-believe PC."""

import contextlib
import importlib.util
import os
import re
import struct
import time
import unittest
from unittest import mock

import spacesweep
from spacesweep import activity, automation, cleanup, fsutil, mover, organizer, recyclebin, winapi
from spacesweep.api import Api
from spacesweep.jobs import Cancelled, Job

from .test_core import TempCase, write

ROOT = os.path.dirname(spacesweep.__file__)
REAL_TIME = time.time


def plain(path):
    return os.path.normcase(os.path.abspath(path[4:] if path.startswith("\\\\?\\") else path))


@unittest.skipUnless(os.name == "nt", "Windows paths and junctions")
class FakePC(TempCase):
    """A whole user profile in a sandbox. Every rule runs for real; only the junk may disappear."""

    PERSONAL = [
        r"Documents\tesis.docx", r"Documents\Cache\importante.txt", r"Documents\Temp\notas.txt", r"Pictures\boda.jpg", r"Desktop\cuentas.xlsx",
        r"Downloads\contrato.pdf", r"Videos\hijos.mp4", r"OneDrive\Documentos\nube.docx", r"Saved Games\partida.sav", r".ssh\id_ed25519",
        r".claude\settings.json", r".lmstudio\models\m.gguf", r".ollama\models\blob", r"proyecto\.git\HEAD", r"proyecto\src\main.py",
        r"AppData\Local\Google\Chrome\User Data\Default\Login Data", r"AppData\Local\Google\Chrome\User Data\Default\Bookmarks",
        r"AppData\Local\Google\Chrome\User Data\Default\History", r"AppData\Local\Google\Chrome\User Data\Default\Network\Cookies",
        r"AppData\Local\Google\Chrome\User Data\Default\Local Storage\leveldb\1.ldb", r"AppData\Local\Microsoft\Edge\User Data\Default\Login Data",
        r"AppData\Local\Microsoft\Outlook\correo.pst", r"AppData\Local\Packages\5319275A.WhatsAppDesktop_cv1g1gvanyjgm\LocalState\messages.db",
        r"AppData\Local\Packages\MSTeams_8wekyb3d8bbwe\LocalCache\Microsoft\MSTeams\EBWebView\Default\Cookies",
        r"AppData\Local\Android\Sdk\platform-tools\adb.exe", r"AppData\Local\Docker\wsl\disk\docker_data.vhdx",
        r"AppData\Roaming\Mozilla\Firefox\Profiles\x\logins.json", r"AppData\Roaming\Code\User\settings.json", r"AppData\Roaming\Code\Backups\sin_guardar",
        r"AppData\Roaming\discord\Local Storage\leveldb\1.ldb", r"AppData\Roaming\Slack\storage\root-state.json",
        r"AppData\Roaming\Zoom\data\zoomus.db", r"AppData\Roaming\Telegram Desktop\tdata\key_datas",
        r"AppData\Roaming\Thunderbird\Profiles\x\Mail\Inbox", r"AppData\Roaming\Thunderbird\Profiles\x\abook.sqlite",
        r"AppData\Roaming\Spotify\prefs", r"AppData\Roaming\Bitcoin\wallet.dat", r"AppData\Local\npm\config",
        r"AppData\Local\Temp\clon\.git\HEAD", r"AppData\Local\Temp\clon\trabajo.txt",
        r"AppData\Local\Temp\claude\p\sesion-con-git\.git\HEAD", r"AppData\Local\Temp\claude\p\sesion-con-git\codigo.py",
    ]

    def setUp(self):
        super().setUp()
        self.disk = self.p("disco")
        self.home = os.path.join(self.disk, "Users", "ana")
        local, roam = os.path.join(self.home, "AppData", "Local"), os.path.join(self.home, "AppData", "Roaming")
        env = {"SystemDrive": self.disk, "SystemRoot": os.path.join(self.disk, "Windows"), "ProgramData": os.path.join(self.disk, "ProgramData"),
               "USERPROFILE": self.home, "LOCALAPPDATA": local, "APPDATA": roam, "TEMP": os.path.join(local, "Temp"), "TMP": os.path.join(local, "Temp")}
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        import winreg
        spec = importlib.util.spec_from_file_location("spacesweep._cleanup_fake", os.path.join(ROOT, "cleanup.py"))
        self.cl = importlib.util.module_from_spec(spec)
        with mock.patch.object(winreg, "OpenKey", side_effect=OSError):  # don't look up the real Steam
            spec.loader.exec_module(self.cl)
        for r in self.cl.RULES:
            for path in r["paths"]:
                self.assertTrue(plain(path).startswith(plain(self.disk)), f"{r['id']} would leave the sandbox: {path}")

        for rel in self.PERSONAL:
            write(os.path.join(self.home, rel), rel.encode())
        write(os.path.join(self.disk, "Proyectos", "app", "main.c"), b"int main;")
        write(os.path.join(self.disk, "Windows", "System32", "kernel32.dll"), b"MZ")
        write(os.path.join(self.disk, "Windows", "Installer", "a.msi"), b"msi")
        self.recent = write(os.path.join(local, "Temp", "instalando", "ahora.bin"), b"en uso")
        soon = REAL_TIME() + 20 * 86400 - 3600
        os.utime(self.recent, (soon, soon))
        self.junk = {}
        for r in self.cl.RULES:
            if r["group"] in ("safe", "review") and r.get("mode") != "recyclebin":
                base = os.path.join(local, "Temp", "claude", "p") if r["id"] == "ai_sessions" else None
                for path in [base] if base else r["paths"]:
                    path = path.replace("*", "Default" if "User Data" in path else "x")
                    is_file = os.path.splitext(path)[1] in (".db", ".sqlite", ".DMP")
                    self.junk.setdefault(r["id"], []).append(write(path if is_file else os.path.join(path, "basura", "b.bin"), b"j" * 100))
        # Links from junk folders to personal ones: cleaning must remove at most the link.
        docs = os.path.join(self.home, "Documents")
        for where in (os.path.join(local, "Temp"), os.path.join(local, "Google", "Chrome", "User Data", "Default", "Cache"), os.path.join(local, "CrashDumps", "basura")):
            mover._make_junction(os.path.join(where, "enlace"), docs)

    def snapshot(self):
        out = {}
        for path, *_ in fsutil.walk_files(self.disk):
            if "\\SpaceSweep\\" not in path:  # our own log and settings
                with open(path, "rb") as fh:
                    out[path] = fh.read()
        return out

    @contextlib.contextmanager
    def world(self):
        """20 days later, as administrator, and with any deletion outside the sandbox turned into a test failure."""
        def guarded(fn):
            def inner(path, *a, **k):
                assert plain(str(path)).startswith(plain(self.tmp)), f"outside the sandbox: {path}"
                return fn(path, *a, **k)
            return inner
        with contextlib.ExitStack() as st:
            for name in ("remove", "unlink", "rmdir", "rename"):
                st.enter_context(mock.patch.object(os, name, guarded(getattr(os, name))))
            st.enter_context(mock.patch("time.time", lambda: REAL_TIME() + 20 * 86400))
            for name, fake in (("is_admin", lambda: True), ("run_hidden", lambda *a, **k: (1, "")), ("recycle_bin_info", lambda *a: (0, 0)),
                               ("empty_recycle_bin", lambda *a: False), ("list_drives", lambda *a, **k: [])):
                st.enter_context(mock.patch.object(winapi, name, fake))
            yield

    def test_everything_selected_deletes_only_junk(self):
        before = self.snapshot()
        junk = {p for ps in self.junk.values() for p in ps}
        ids = [r["id"] for r in self.cl.RULES]  # even the ones the page never lets you pick
        with self.world():
            seen = {i for rid in self.junk for i, _ in self.cl.preview(Job("t"), rid, self.disk)["items"]}
            rep = self.cl.clean(Job("t"), ids, self.disk)
        after = self.snapshot()
        self.assertEqual({p for p in before if p not in after}, junk)
        self.assertEqual({p: c for p, c in before.items() if p not in junk}, after)
        self.assertEqual(sorted(i["id"] for i in rep["items"] if i["deleted"]), sorted(self.junk))
        self.assertEqual({plain(p) for p in seen}, {plain(p) for p in junk})  # "Show files" told the truth
        e = activity.recent()["entries"][0]
        self.assertEqual((e["kind"], e["files"]), ("clean", sum(i["deleted"] for i in rep["items"])))
        self.assertTrue({plain(p) for p in junk} <= {plain(p) for p, _ in activity.detail(e["id"])["items"]})

    def test_weekly_cleanup_only_touches_the_safe_group(self):
        before = self.snapshot()
        safe = {p for r in self.cl.RULES if r["group"] == "safe" for p in self.junk[r["id"]]}
        with self.world(), mock.patch.object(automation, "cleanup", self.cl), mock.patch.object(automation, "system_drive", lambda: self.disk):
            automation.run_clean_safe(notifier=lambda *a: None)
        self.assertEqual({p for p in before if p not in self.snapshot()}, safe)
        self.assertTrue(activity.recent()["entries"][0]["auto"])

    def test_simple_mode_only_deletes_what_comes_back(self):
        before = self.snapshot()
        may = {p for r in self.cl.RULES if r["group"] == "safe" and r["back"] != "gone" for p in self.junk[r["id"]]}
        with self.world(), mock.patch.object(self.cl, "SIMPLE_MIN", 1), mock.patch.object(winapi, "recycle_bin_info", lambda *a: (77, 1)):
            res = self.cl.simple_scan(Job("t"), self.disk)
            self.cl.simple_clean(Job("t"), [r["id"] for r in self.cl.RULES], self.disk)  # a page gone wrong asks for everything
        self.assertEqual({p for p in before if p not in self.snapshot()}, may)
        self.assertTrue(activity.recent()["entries"][0]["comes_back"])
        self.assertEqual((sorted(i["id"] for i in res["items"]), res["total"], res["bin"]), (sorted(self.cl.simple_ids()), 100 * len(may), 77))

    def test_the_folders_themselves_are_refused(self):
        with mock.patch.object(winapi, "user_folders", lambda: {"documents": os.path.join(self.home, "Documents")}):
            for path in (self.home, os.path.join(self.home, "Documents"), os.path.join(self.home, "AppData", "Local"),
                         os.path.join(self.disk, "Windows", "System32", "kernel32.dll"), "C:\\"):
                with self.assertRaises(ValueError):
                    fsutil.check_deletable(path)


class Log(TempCase):
    def test_undo_marks_and_broken_lines(self):
        a = activity.add("move", "C:\\x", undo={"type": "move", "src": "C:\\x"})
        activity.add("clean", freed=5, status="cancelled")
        with open(activity._path(), "a", encoding="utf-8") as fh:
            fh.write('{"id": "cortad\n')
        activity._append({"undo_of": a, "time": 1, "ok": 1, "failed": 0})
        r = activity.recent()
        self.assertEqual((r["count"], r["freed"]), (2, 5))
        old = next(e for e in r["entries"] if e["id"] == a)
        self.assertTrue(old["undone"]["ok"] and not old["can_undo"])
        with self.assertRaises(ValueError):
            activity.undo(Job("t"), a)

    def test_log_is_trimmed_not_lost(self):
        with mock.patch.object(activity, "MAX_BYTES", 3000):
            for i in range(60):
                last = activity.add("clean", str(i))
        self.assertEqual(activity.recent()["entries"][0]["id"], last)
        self.assertLess(os.path.getsize(activity._path()), 4000)

    def test_same_instant_and_a_locked_log(self):
        with mock.patch.object(activity.time, "time", return_value=5.0), mock.patch.object(activity, "MAX_BYTES", 1), \
                mock.patch.object(activity.os, "replace", side_effect=PermissionError("in use")):
            ids = [activity.add("clean", str(i)) for i in range(3)]
        self.assertEqual([e["id"] for e in activity.recent()["entries"]], ids[::-1])

    def test_a_full_disk_never_stops_the_work(self):
        with mock.patch("builtins.open", side_effect=OSError("disk full")):
            self.assertTrue(activity.add("clean"))

    def test_cancelled_sort_can_still_be_undone(self):
        for i in range(60):
            write(self.p("dl", f"f{i:02}.txt"))
        plan = organizer._store_plan("downloads", self.p("dl"), [{"src": self.p("dl", f"f{i:02}.txt"), "dest_dir": self.p("dl", "Docs"), "name": f"f{i:02}.txt"} for i in range(60)])
        job, calls = Job("t"), []

        def check():
            calls.append(1)
            if len(calls) == 2:
                raise Cancelled()
        with mock.patch.object(job, "check", check), self.assertRaises(Cancelled):
            organizer.apply_plan(job, plan)
        e = activity.recent()["entries"][0]
        self.assertEqual((e["status"], e["files"], e["can_undo"]), ("cancelled", 49, True))
        self.assertEqual(activity.undo(Job("t"), e["id"]), {"ok": 49, "failed": 0, "errors": []})
        self.assertEqual(len([n for n in os.listdir(self.p("dl")) if n.endswith(".txt")]), 60)
        self.assertFalse(activity.recent()["entries"][0]["can_undo"])

    def test_cancelled_cleanup_is_recorded(self):
        write(self.p("c", "a.bin"), b"x" * 10)
        rule = dict(id="z", group="safe", name=cleanup.T("a", "a"), paths=[self.p("c")])
        job = Job("t")
        with mock.patch.object(cleanup, "RULES", [rule, dict(rule, id="y")]), mock.patch.object(job, "check", side_effect=[None, Cancelled()]), \
                self.assertRaises(Cancelled):
            cleanup.clean(job, ["z", "y"], os.path.splitdrive(self.tmp)[0] + "\\")
        e = activity.recent()["entries"][0]
        self.assertEqual((e["status"], e["freed"]), ("cancelled", 10))


class RecycleBin(TempCase):
    def bin(self, name, original, when, data=b"x"):
        raw = (original + "\0").encode("utf-16-le")
        write(self.p("bin", "$I" + name), struct.pack("<qqqi", 2, len(data), int((when + recyclebin.FILETIME_EPOCH) * 10_000_000), len(original) + 1) + raw)
        write(self.p("bin", "$R" + name), data)

    def test_put_back_picks_the_right_deletion_and_never_overwrites(self):
        now, a, b, c = time.time(), self.p("d", "a.txt"), self.p("d", "b.txt"), self.p("d", "c.txt")
        self.bin("1.txt", a, now - 9999, b"vieja")
        self.bin("2.txt", a, now, b"buena")
        self.bin("3.txt", b, now, b"papelera")
        write(b, b"nueva")
        res = recyclebin.put_back([a, b, c], now - 1, now + 1, [self.p("bin")])
        self.assertEqual((res["restored"], len(res["errors"])), (1, 2))
        for path, want in ((a, b"buena"), (b, b"nueva"), (self.p("bin", "$R3.txt"), b"papelera")):
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), want)
        self.assertEqual(sorted(os.listdir(self.p("bin"))), ["$I1.txt", "$I3.txt", "$R1.txt", "$R3.txt"])

    @unittest.skipUnless(os.name == "nt", "real Recycle Bin")
    def test_real_round_trip(self):
        f, d = write(self.p("uno.txt"), b"hola"), write(self.p("carpeta", "dentro", "dos.txt"), b"adios")
        start = time.time()
        res = fsutil.delete_paths([f, self.p("carpeta")])
        self.assertTrue(all(r["ok"] for r in res), res)
        activity.log_deleted(res, False, start)
        e = activity.recent()["entries"][0]
        if e["missing"]:
            self.skipTest("this drive has no Recycle Bin")
        self.assertEqual(activity.undo(Job("t"), e["id"])["ok"], 2)
        with open(f, "rb") as fh, open(d, "rb") as gh:
            self.assertEqual((fh.read(), gh.read()), (b"hola", b"adios"))


class Cards(unittest.TestCase):
    def js(self, *parts):
        with open(os.path.join(ROOT, "ui", *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_every_deletable_rule_has_a_full_card(self):
        js = self.js("pages", "activity.js")
        for r in cleanup.RULES:
            if r["group"] in ("safe", "review"):
                self.assertIn(r["back"], ("rebuild", "download", "gone"), r["id"])
                for key in (f"b_{r['back']}: ", f"d_{r['back']}: ", f"w_{r['why']}: "):
                    self.assertEqual(js.count(key), 2, f"{r['id']}: {key}")
            else:
                self.assertNotIn("back", r)

    def test_every_kind_has_words_in_both_languages(self):
        kinds = {"startup_on", "startup_off", "shellmenu_on", "shellmenu_off", "move", "archive"}
        for name in os.listdir(ROOT):
            if name.endswith(".py"):
                with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
                    text = fh.read()
                kinds |= set(re.findall(r'(?:activity\.add\(|return add\(|dict\(kind=)"(\w+)"', text))
        js = self.js("pages", "activity.js")
        self.assertGreater(len(kinds), 20)
        for k in kinds:
            self.assertEqual(len(re.findall(rf"\bk_{k}: ", js)), 2, k)


class SimpleMode(TempCase):
    def test_every_item_has_a_plain_name(self):
        self.assertEqual([r["id"] for r in cleanup.RULES if r.get("plain")], cleanup.simple_ids())
        for rid in ("recycle_bin", "user_temp", "crash_dumps", "ai_sessions", "win_installer"):
            self.assertNotIn(rid, cleanup.simple_ids())

    def test_mode_is_simple_until_changed(self):
        api = Api()
        self.assertEqual(api.info()["mode"], "simple")
        api.save_settings({"mode": "advanced"})
        self.assertEqual(Api().info()["mode"], "advanced")
        api.save_settings({"mode": "simple"})
        api._dock_mode = True
        self.assertEqual(api.info()["mode"], "advanced")


class Recorded(TempCase):
    def run_job(self, api, job_id):
        for _ in range(200):
            s = api.job(job_id)
            if s["status"] != "running":
                return s
            time.sleep(0.05)
        self.fail("job did not finish")

    def test_api_records_failures_and_successes(self):
        api = Api()
        entry = lambda r: dict(kind="dism", freed=(r or {}).get("freed", 0))
        self.run_job(api, api._start_logged("x", lambda job: {"freed": 3}, entry=entry))
        with mock.patch("traceback.print_exc"):
            self.run_job(api, api._start_logged("x", lambda job: 1 / 0, entry=entry))
        self.assertEqual([(e["status"], e["freed"]) for e in api.activity_list()["entries"]], [("error", 0), ("done", 3)])

    def test_permanent_delete_from_the_page(self):
        f = write(self.p("x.bin"), b"1234")
        api = Api()
        self.run_job(api, api.delete([f], True))
        e = api.activity_list()["entries"][0]
        self.assertEqual((e["kind"], e["freed"], e["can_undo"]), ("delete", 4, False))

    @unittest.skipUnless(os.environ.get("SPACESWEEP_TEST_MOVE_DRIVE"), "set SPACESWEEP_TEST_MOVE_DRIVE=J:\\ to test a real move")
    def test_move_and_undo(self):
        import shutil
        import tempfile
        dest = tempfile.mkdtemp(prefix="spacesweep-movetest-", dir=os.environ["SPACESWEEP_TEST_MOVE_DRIVE"])
        self.addCleanup(shutil.rmtree, dest, True)
        write(self.p("data", "a.txt"), b"hola")
        api = Api()
        s = self.run_job(api, api.move_run(self.p("data"), dest, True, True))
        self.assertEqual(s["status"], "done", s["error"])
        e = api.activity_list()["entries"][0]
        self.assertEqual((e["kind"], e["can_undo"]), ("move", True))
        self.assertEqual(self.run_job(api, api.activity_undo(e["id"]))["status"], "done")
        self.assertFalse(fsutil.is_link_path(self.p("data")))
        self.assertTrue(os.path.isfile(self.p("data", "a.txt")))
        self.assertFalse(api.activity_list()["entries"][0]["can_undo"])


if __name__ == "__main__":
    unittest.main()
