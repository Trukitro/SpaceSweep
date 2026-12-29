"""The object the web UI talks to (pywebview js_api, or the local HTTP bridge).

Public methods are callable from JavaScript; everything internal starts with
an underscore so pywebview does not expose it.
"""

import locale
import re
import os
import sys
import time

from . import APP_NAME, __version__, activity, analyzer, cleanup, devprojects, duplicates, fsutil, history, organizer, scanner, winapi
from .jobs import Cancelled, JobManager


class Api:
    def __init__(self):
        self._jobs = JobManager()
        self._window = None
        self._startup_path = None
        self._desktop = None
        self._dock_mode = False

    # ------------------------------------------------------------ app
    def info(self):
        settings = fsutil.load_json("settings.json", {})
        lang = settings.get("lang")
        if lang not in ("es", "en"):
            loc = (locale.getlocale()[0] or "") + os.environ.get("LANG", "")
            lang = "es" if loc.lower().startswith(("es", "spanish")) else "en"
        return {
            "name": APP_NAME,
            "version": __version__,
            "admin": winapi.is_admin(),
            "windows": winapi.IS_WINDOWS,
            "lang": lang,
            "theme": settings.get("theme", "system"),
            "check_updates": settings.get("check_updates", True),
            "mode": "advanced" if self._dock_mode or settings.get("mode") == "advanced" else "simple",
            "folders": winapi.user_folders(),
            "home": os.path.expanduser("~"),
            "native": self._window is not None,
            "python": sys.version.split()[0],
            "dock_mode": self._dock_mode,
        }

    def save_settings(self, data):
        settings = fsutil.load_json("settings.json", {})
        settings.update({k: v for k, v in (data or {}).items() if k in ("lang", "theme", "check_updates", "mode")})
        fsutil.save_json("settings.json", settings)
        return settings

    def drives(self):
        drives = winapi.list_drives(include_stuck=True)
        try:
            history.log_free([d for d in drives if d["type"] == "fixed" and not d.get("stuck")])
        except OSError:
            pass
        return drives

    def relaunch_admin(self):
        if winapi.relaunch_as_admin():
            if self._window is not None:
                self._window.destroy()
            else:
                os._exit(0)
            return True
        return False

    def open_path(self, path):
        return winapi.open_in_explorer(path)

    def open_tool(self, name):
        return winapi.open_tool(name)

    def pick_folder(self, start=None):
        if self._window is None:
            return None  # browser mode: the UI asks for a typed path instead
        import webview
        dialog = getattr(getattr(webview, "FileDialog", None), "FOLDER", None)
        if dialog is None:
            dialog = webview.FOLDER_DIALOG
        res = self._window.create_file_dialog(dialog, directory=start or "")
        return res[0] if res else None

    def path_exists(self, path):
        return bool(path) and os.path.isdir(path)

    # ------------------------------------------------------------ jobs
    def job(self, job_id):
        return self._jobs.get(job_id)

    def cancel(self, job_id):
        return self._jobs.cancel(job_id)

    def _folder(self, path):
        if not path or not os.path.isdir(path):
            raise ValueError(f"La carpeta no existe / folder not found: {path}")
        return os.path.abspath(path)

    def _start_logged(self, job_kind, fn, *args, entry):
        """Start a job and record what it did. entry(result) -> activity.add arguments, or None to record nothing.
        entry(None) is asked when the job was cancelled or failed after it may have changed something."""
        def run(job, *a):
            try:
                res = fn(job, *a)
            except Exception as exc:
                e = entry(None)
                if e:
                    activity.add(**e, status="cancelled" if isinstance(exc, Cancelled) else "error", note=str(exc)[:300] or None)
                raise
            e = entry(res)
            if e:
                activity.add(**e)
            return res
        return self._jobs.start(job_kind, run, *args)

    # ------------------------------------------------------------ activity log (v1.10)
    def activity_list(self):
        return activity.recent()

    def activity_detail(self, entry_id):
        return activity.detail(str(entry_id))

    def activity_undo(self, entry_id):
        return self._jobs.start("activity-undo", activity.undo, str(entry_id))

    # ------------------------------------------------------------ features
    def cleanup_scan(self, drive_root):
        return self._jobs.start("cleanup-scan", cleanup.scan, drive_root)

    def cleanup_run(self, rule_ids, drive_root):
        return self._jobs.start("cleanup-run", cleanup.clean, list(rule_ids), drive_root)

    def cleanup_preview(self, rule_id, drive_root):
        """The exact files a cleanup row would delete. Read-only."""
        return self._jobs.start("cleanup-preview", cleanup.preview, str(rule_id), drive_root)

    def simple_scan(self):
        return self._jobs.start("simple-scan", cleanup.simple_scan)

    def simple_run(self, rule_ids):
        """Simple mode's button. The engine drops anything that isn't on its own short list."""
        return self._jobs.start("simple-run", cleanup.simple_clean, list(rule_ids))

    def simple_move_find(self):
        """Folders simple mode may offer to move, each with its disk already chosen. Read-only."""
        from . import simplemove
        return self._jobs.start("simple-move-find", simplemove.propose)

    def simple_move_run(self, src):
        from . import simplemove
        return self._start_logged("move", simplemove.run, src, entry=self._moved)

    def simple_move_pending(self):
        from . import simplemove
        return simplemove.pending()

    def disk_scan(self, root):
        return self._jobs.start("disk-scan", scanner.scan, self._folder(root))

    def disk_children(self, scan_id, rel=""):
        return scanner.children(scan_id, rel)

    def downloads_analyze(self, folder, lang="es"):
        return self._jobs.start("downloads", organizer.analyze_downloads, self._folder(folder), lang)

    def media_plan(self, folder, lang="es"):
        return self._jobs.start("media-plan", organizer.plan_media_by_date, self._folder(folder), lang)

    def plan_apply(self, plan_id, exclude=None):
        return self._jobs.start("plan-apply", organizer.apply_plan, plan_id, exclude or [])

    def undo_info(self, kind=None):
        return organizer.last_undo(kind)

    def undo_run(self, name):
        return self._jobs.start("undo", organizer.undo, name)

    def folder_analyze(self, folder):
        return self._jobs.start("analyze", analyzer.analyze, self._folder(folder))

    def duplicates_find(self, folders, min_mb=1, reference=None):
        folders = [self._folder(f) for f in folders]
        reference = [self._folder(f) for f in (reference or [])]
        return self._jobs.start("duplicates", duplicates.find, folders, int(float(min_mb) * 1024 * 1024), reference)

    # ------------------------------------------------------------ move to another drive (v0.5)
    def move_check(self, src, dest_root, link=True):
        from . import mover
        size, files, target = mover.check(src, dest_root, bool(link))
        return {"size": size, "files": files, "target": target}

    def move_run(self, src, dest_root, link=True, ack=False):
        from . import mover
        return self._start_logged("move", mover.move, src, dest_root, bool(link), bool(ack), entry=self._moved)

    @staticmethod
    def _moved(r):
        return r and dict(kind="move" if r["link"] else "archive", subject=r["src"], size=r["size"], files=r["files"], target=r["target"],
                          undo={"type": "move", "src": r["src"]})

    def move_drives(self):
        """Every drive with dock/USB, SSD/HDD and stability over the last 7 days."""
        from . import movesafety
        return self._jobs.start("move-drives", lambda job: {"drives": movesafety.drives(job),
                                                             "system": os.environ.get("SystemDrive", "C:")[0].upper()})

    def move_safety(self, src, dest_root, link=True):
        """Verdict for one folder and one target drive (inspection is cached)."""
        from . import mover

        def run(job):
            v = mover.safety(self._folder(src), dest_root, job, bool(link))
            info = v["info"]
            return {"level": v["level"], "reasons": v["reasons"], "drive": v["drive"], "best": v["best"], "tier": v["tier"],
                    "info": {k: info.get(k) for k in ("app", "roles", "hot", "config", "on_path", "running", "safer", "prefer", "used_days", "files")},
                    "smoke": [" ".join([os.path.basename(c[0])] + c[1:]) for c in info.get("smoke", [])]}
        return self._jobs.start("move-safety", run)

    def move_restore(self, src):
        from . import mover
        return self._start_logged("move-restore", mover.restore, src,
                                  entry=lambda r: r and dict(kind="move_back", subject=r["src"], size=r["size"]))

    def candidates_find(self, drive_root="C:\\"):
        """Look for big folders that can leave the drive. Read-only."""
        from . import candidates
        return self._jobs.start("candidates", candidates.find, drive_root)

    def candidates_last(self):
        from . import candidates
        return candidates.last()

    def versions_archive(self, parent, names, dest_root):
        from . import mover
        return self._start_logged("versions", mover.archive_versions, self._folder(parent), list(names), dest_root, entry=self._moved)

    def move_free(self, src):
        """Delete the original kept after a move (checks the copy first)."""
        from . import mover
        return self._start_logged("move-free", mover.free_original, src,
                                  entry=lambda r: r and dict(kind="move_free", subject=r["src"], size=r["freed"], freed=r["freed"]))

    def move_list(self):
        from . import mover
        return mover.list_moves()

    def move_suggestions(self):
        from . import mover
        return self._jobs.start("move-suggest", lambda job: mover.suggestions())

    # ------------------------------------------------------------ similar photos (v0.6)
    def photos_find(self, folders, threshold=6):
        from . import photos
        folders = [self._folder(f) for f in folders]
        return self._jobs.start("photos", photos.find_similar, folders, max(1, min(15, int(threshold))))

    def photo_thumb(self, path, px=120):
        from . import photos
        if not os.path.isfile(path):
            return None
        return photos.thumb_data_uri(path, int(px))

    # ------------------------------------------------------------ compress / planner / updates (v0.7)
    def compress_candidates(self):
        from . import compress
        return self._jobs.start("compress-candidates", lambda job: compress.candidates(job))

    def compress_status(self, path):
        from . import compress
        return self._jobs.start("compress-status", compress.status, self._folder(path))

    def compress_run(self, path, algo="LZX"):
        from . import compress
        return self._start_logged(
            "compress", compress.compress, self._folder(path), algo,
            entry=lambda r: dict(kind="compress", subject=path, size=(r or {}).get("before", 0), freed=(r or {}).get("saved", 0),
                                 undo={"type": "compress", "path": path}))

    def compress_undo(self, path):
        from . import compress
        return self._start_logged("decompress", compress.decompress, self._folder(path),
                                  entry=lambda r: dict(kind="decompress", subject=path, size=(r or {}).get("after", 0)))

    def plan_build(self, drive_root, target_gb):
        from . import planner
        return self._jobs.start("plan", planner.build, drive_root, int(float(target_gb) * 1024 ** 3))

    def update_check(self, force=False):
        from . import updates
        return updates.check(bool(force))

    def changelog(self):
        from . import updates
        return updates.changelog()

    def whats_new(self):
        from . import updates
        return updates.whats_new()

    def open_url(self, url):
        import webbrowser
        if not str(url).startswith("https://github.com/Trukitro/SpaceSweep"):
            raise ValueError("only SpaceSweep release links are opened")
        return webbrowser.open(url)

    # ------------------------------------------------------------ USB disks (v1.1)
    def dock_scan(self, smart=True):
        from . import dockdiag
        return self._jobs.start('dock-diagnosis', dockdiag.scan, bool(smart))

    def transfer_start(self, source='C', target='H', seconds=1800):
        from . import transfermon
        return transfermon.start(source, target, seconds)

    def transfer_status(self):
        from . import transfermon
        return transfermon.snapshot()

    def transfer_stop(self):
        from . import transfermon
        return transfermon.stop()

    def transfer_history(self):
        from . import transfermon
        return transfermon.history()

    def transfer_export(self):
        from . import transfermon
        return transfermon.export()

    # ------------------------------------------------------------ fast copy to a dock (v1.4)
    def pick_files(self):
        if self._window is None:
            return []
        import webview
        dialog = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
        if dialog is None:
            dialog = webview.OPEN_DIALOG
        return list(self._window.create_file_dialog(dialog, allow_multiple=True) or [])

    def fastcopy_plan(self, sources, dest):
        from . import fastcopy

        def summary(job):
            p = fastcopy.plan(list(sources), dest, job)
            p.pop("items")
            return p
        return self._jobs.start("fastcopy-plan", summary)

    def fastcopy_run(self, sources, dest, workers=4, pack_small=False):
        from . import fastcopy
        return self._start_logged("fastcopy", fastcopy.run, list(sources), dest, max(1, min(8, int(workers))), bool(pack_small),
                                  entry=lambda r: dict(kind="copy", subject=dest))

    def fastcopy_history(self):
        from . import fastcopy
        return fastcopy.history()

    # ------------------------------------------------------------ disk repair (v1.5)
    def repair_scan(self):
        from . import diskrepair
        return self._jobs.start("repair-scan", diskrepair.scan)

    def repair_run(self, letter):
        from . import diskrepair
        return self._start_logged("repair-run", diskrepair.repair, str(letter)[:1],
                                  entry=lambda r: r and dict(kind="repair", subject=str(letter)[:1].upper() + ":"))

    def dock_history(self):
        from . import dockdiag
        return dockdiag.history()

    def dock_benchmark(self, dock_id, roots, mb=64, together=False, write=False):
        from . import dockdiag
        return self._jobs.start('dock-benchmark', dockdiag.benchmark, str(dock_id), list(roots),
                                max(16, min(1024, int(mb))), bool(together), bool(write))

    def dock_model(self, dock_id, model):
        from . import dockdiag
        return dockdiag.save_model(str(dock_id), model)

    def dock_downloads(self):
        import webbrowser
        from .dockdiag import DOWNLOADS
        return webbrowser.open(DOWNLOADS)

    def dock_export(self):
        from . import dockdiag
        return dockdiag.export_report()

    def usb_scan(self):
        from . import usbdisks
        return self._jobs.start("usb-scan", usbdisks.scan)

    def usb_live(self):
        from . import usbdisks
        return usbdisks.live()

    def usb_disable_suspend(self):
        from . import usbdisks
        res = usbdisks.disable_selective_suspend()
        activity.add("usb_suspend")
        return res

    def disk_lookup(self, letter):
        from . import diskguard
        return diskguard.disk_for_letter(letter)

    def disk_disable(self, instance, info=None):
        from . import diskguard
        return self._start_logged(
            "disk-off", lambda job: diskguard.disable(instance, info, job=job),
            entry=lambda r: r and r["ok"] and dict(kind="disk_off", subject=self._disk_name(info, instance),
                                                   undo={"type": "disk_on", "instance": instance}))

    @staticmethod
    def _disk_name(info, instance):
        info = info or {}
        return " ".join(str(x) for x in (info.get("letter"), info.get("label") or info.get("name")) if x) or instance

    def disk_enable(self, instance):
        from . import diskguard
        return self._start_logged("disk-on", lambda job: diskguard.enable(instance, job=job),
                                  entry=lambda r: r and r["ok"] and dict(kind="disk_on", subject=instance))

    def disks_disabled(self):
        from . import diskguard
        return diskguard.disabled_list()

    def disk_forget(self, instance):
        from . import diskguard
        return diskguard.forget(instance)

    def bench_run(self, roots, mb=256, together=False):
        from . import bench
        roots = [r if r.endswith("\\") else r + "\\" for r in roots]
        for r in roots:
            if not re.fullmatch(r"[A-Za-z]:\\", r):
                raise ValueError(r)
        return self._jobs.start("bench", bench.test_many, roots, max(16, min(4096, int(mb))), bool(together))

    # ------------------------------------------------------------ report (v1.0)
    def report_export(self, lang="es"):
        from . import report
        return self._jobs.start("report", report.export, None, lang if lang in ("es", "en") else "es")

    def report_open(self, path):
        name = os.path.basename(str(path))
        if not (name.startswith("SpaceSweep-report-") and name.endswith((".html", ".csv")) and os.path.isfile(path)):
            raise ValueError("not a SpaceSweep report")
        os.startfile(path)
        return True

    # ------------------------------------------------------------ hard links / shell menu / restore points (v0.9)
    def startup_path(self):
        path, self._startup_path = self._startup_path, None
        return path

    def duplicates_hardlink(self, pairs):
        pairs = [(str(d), str(k)) for d, k in pairs]
        return self._jobs.start("hardlink", duplicates.hardlink, pairs)

    # ------------------------------------------------------------ background (tray, start with Windows, notices)
    def background_get(self):
        from . import background
        mon = self._desktop.monitor if self._desktop else None
        return {"settings": background.get_settings(), "running": bool(self._desktop and self._desktop.tray),
                "notices": background.notices()[:20], "status": mon.summary() if mon else None}

    def background_set(self, data):
        from . import background
        background.save_settings(data)
        return self.background_get()

    def background_test(self):
        from . import background
        title, body = background.text("back_t"), background.text("back_b")
        if self._desktop:
            self._desktop.notify(title, body)
        else:
            from .automation import notify
            notify(title, body)
        return True

    def shellmenu_status(self):
        from . import shellmenu
        return shellmenu.status()

    def shellmenu_set(self, on, lang="es"):
        from . import shellmenu
        res = shellmenu.install(lang) if on else shellmenu.uninstall()
        activity.add("shellmenu_on" if on else "shellmenu_off")
        return res

    def restore_points(self):
        from . import winmaint
        return self._jobs.start("restore-points", lambda job: winmaint.restore_points())

    def restore_delete_oldest(self, drive="C:"):
        from . import winmaint
        return self._start_logged("restore-delete", lambda job: winmaint.delete_oldest_restore_point(drive),
                                  entry=lambda r: r and dict(kind="restore_point", subject=drive, size=r["freed"], freed=r["freed"]))

    # ------------------------------------------------------------ recycle bin / recordings (v0.8)
    def recycle_summary(self):
        from . import recyclebin
        return self._jobs.start("recycle", lambda job: recyclebin.summary())

    def recycle_empty_older(self, days):
        from . import recyclebin
        days = int(days)
        if days < 1:
            raise ValueError("days must be >= 1")
        return self._jobs.start("recycle-empty", lambda job: recyclebin.empty_older_than(days, job=job))

    def recordings_scan(self):
        from . import recordings
        return self._jobs.start("recordings", recordings.scan)

    # ------------------------------------------------------------ startup apps (v1.6)
    def startup_scan(self):
        from . import startup
        return self._jobs.start("startup", startup.scan)

    def startup_set(self, kind, ref, enabled, delayed=False, name=None):
        from . import startup
        ref = dict(ref or {})
        res = startup.set_enabled(str(kind), ref, bool(enabled), bool(delayed))
        if res and res.get("ok"):
            activity.add("startup_on" if enabled else "startup_off", str(name or ref.get("name") or ref.get("task") or ref.get("service") or ""),
                         undo={"type": "startup", "entry": str(kind), "ref": ref, "enabled": not enabled, "delayed": bool(delayed)})
        return res

    def startup_close(self, exe):
        from . import startup
        res = startup.close_now(str(exe or ""))
        if res["ok"]:
            activity.add("app_close", str(exe))
        return res

    # ------------------------------------------------------------ component store (v0.5)
    def dism_analyze(self):
        from . import winmaint
        return self._jobs.start("dism-analyze", winmaint.analyze)

    def dism_cleanup(self):
        from . import winmaint
        return self._start_logged("dism-clean", winmaint.cleanup,
                                  entry=lambda r: dict(kind="dism", size=(r or {}).get("freed", 0), freed=(r or {}).get("freed", 0)))

    # ------------------------------------------------------------ history (v0.2)
    def history_roots(self):
        return history.roots()

    def history_compare(self, key, older_id=None, newer_id=None):
        return history.compare(key, older_id, newer_id)

    def history_free(self, drive):
        return history.free_series(drive)

    def history_used_change(self, drive, days=7):
        return history.used_change(drive, days)

    def history_rules(self, drive):
        growth = history.rule_growth(drive)
        names = {r["id"]: r["name"] for r in cleanup.RULES}
        for item in growth["items"]:
            item["name"] = names.get(item["id"], {"es": item["id"], "en": item["id"]})
        return growth

    # ------------------------------------------------------------ developer projects (v0.2)
    def dev_roots(self):
        return devprojects.default_roots(winapi.user_folders())

    def dev_scan(self, roots, inactive_days=90):
        roots = [self._folder(r) for r in roots]
        return self._jobs.start("dev-scan", devprojects.scan, roots, int(inactive_days))

    # ------------------------------------------------------------ automation (v0.3)
    def auto_status(self):
        from . import automation
        return automation.status()

    def auto_save(self, settings):
        from . import automation
        return automation.save_settings(settings)

    def auto_test_notify(self, title, body):
        from . import automation
        return automation.notify(title, body)

    def auto_run(self, mode):
        from . import automation

        def run(job, mode):
            job.update(progress=-1)
            return automation.run_check() if mode == "check" else automation.run_clean_safe()
        return self._jobs.start("auto-run", run, mode)

    # ------------------------------------------------------------ inventory (v0.4)
    def inv_programs(self):
        from . import inventory
        return self._jobs.start("programs", lambda job: inventory.programs(job))

    def inv_uninstall(self, program_id, command):
        from . import inventory
        res = inventory.uninstall_program(program_id, command)
        activity.add("uninstall", str(program_id).split(":", 1)[-1])
        return res

    def inv_games(self):
        from . import inventory
        return self._jobs.start("games", lambda job: inventory.games(job))

    def inv_game_uninstall(self, platform, game_id):
        from . import inventory
        res = inventory.game_uninstall(platform, str(game_id))
        activity.add("uninstall", f"{platform} {game_id}")
        return res

    def inv_devtools(self):
        from . import inventory

        def run(job):
            data = inventory.devtools(job)
            data["models"] = inventory.ai_models()
            return data
        return self._jobs.start("devtools", run)

    def inv_docker_prune(self, all_images=False):
        from . import inventory
        return self._start_logged("docker-prune", lambda job: inventory.docker_prune(bool(all_images)),
                                  entry=lambda r: r and any(s["result"][0] == 0 for s in r) and dict(kind="docker", all_images=bool(all_images)))

    def inv_wsl_sparse(self, name):
        from . import inventory
        names = {d["name"] for d in inventory.wsl_distros() if not d.get("docker")}
        if name not in names:
            raise ValueError("unknown distro")
        return self._start_logged("wsl-sparse", lambda job: inventory.wsl_set_sparse(name),
                                  entry=lambda r: r and r[-1]["result"][0] == 0 and dict(kind="wsl_sparse", subject=name))

    def inv_ollama_rm(self, name):
        from . import inventory
        res = inventory.ollama_rm(name)
        if res[0] == 0:
            activity.add("ai_model", name)
        return res

    def delete(self, paths, permanent=False):
        def run(job, paths, permanent):
            job.update(message="deleting", progress=-1)
            started = time.time()
            results = fsutil.delete_paths(paths, permanent)
            activity.log_deleted(results, permanent, started)
            return {"results": results,
                    "ok": sum(1 for r in results if r["ok"]),
                    "freed": sum(r["size"] for r in results if r["ok"]),
                    "permanent": permanent}
        return self._jobs.start("delete", run, list(paths), bool(permanent))
