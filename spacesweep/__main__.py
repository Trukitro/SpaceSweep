"""Entry point: `python -m spacesweep` (native window) or `--browser`."""

import argparse
import os
import sys

from . import APP_NAME, __version__
from . import fsutil
from .api import Api


def ui_dir():
    if hasattr(sys, "_MEIPASS"):  # PyInstaller build
        return os.path.join(sys._MEIPASS, "spacesweep", "ui")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")


class Desktop:
    """Tray icon + background monitor around the native window. Closing the window hides it to the tray
    (when that setting is on); "Quit" in the tray menu really exits."""

    def __init__(self, api, window):
        self.api, self.window = api, window
        self.quitting = False
        self.tray = self.monitor = None
        window.events.closing += self.on_closing

    def start(self):
        from . import background, tray
        if not tray.winapi.IS_WINDOWS:
            return
        self.tray = tray.Tray(self.show, self.quit, background.set_startup, background.startup_enabled,
                              self.on_message, background._lang)
        self.tray.start()
        if not self.api._dock_mode:
            self.monitor = background.MonitorThread(self.notify, self.tray.set_tooltip)
            self.monitor.start()
        self.api._desktop = self

    def stop(self):
        if self.monitor:
            self.monitor.stop()
        if self.tray:
            self.tray.stop()

    def notify(self, title, body, page=None):
        if not (self.tray and self.tray.notify(title, body, page)):
            from .automation import notify
            notify(title, body)

    def show(self, page=None):
        try:
            self.window.show()
            self.window.restore()
            if page:
                self.window.evaluate_js(f"typeof go === 'function' && go({page!r})")
        except Exception:
            pass

    def on_message(self, msg):
        if msg == 'dock':
            self.show('dock')
        elif msg.startswith("open:"):
            self.api._startup_path = msg[5:]
            self.show()
            self.window.evaluate_js("typeof openStartupPath === 'function' && openStartupPath()")
        else:
            self.show()

    def on_closing(self):
        from . import background
        if self.quitting or not self.tray or not background.get_settings()["tray"]:
            return True
        self.window.hide()
        s = fsutil.load_json("settings.json", {})
        if not s.get("tray_hint_shown"):
            s["tray_hint_shown"] = True
            fsutil.save_json("settings.json", s)
            self.notify(background.text("back_t"), background.text("back_b"))
        return False  # cancel the close: keep running in the tray

    def quit(self):
        self.quitting = True
        self.window.destroy()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) == 3 and argv[0] == '--dock-worker':
        from .dockdiag import worker_main
        worker_main(argv[1], argv[2])
        return
    parser = argparse.ArgumentParser(prog="spacesweep", description=f"{APP_NAME} {__version__}")
    parser.add_argument('--dock', action='store_true', help='open the dedicated dock diagnostics workspace')
    parser.add_argument("--browser", action="store_true", help="open the UI in your web browser instead of a window")
    parser.add_argument("--port", type=int, default=0, help="port for --browser mode (default: random)")
    parser.add_argument("--no-open", action="store_true", help="with --browser: don't open a browser tab")
    parser.add_argument("--debug", action="store_true", help="enable the WebView developer tools")
    parser.add_argument("--check", action="store_true", help="background check: free-space alert + Downloads rules, then exit")
    parser.add_argument("--clean-safe", action="store_true", help="clean the 'safe' Cleanup group on the system drive, then exit")
    parser.add_argument("--open", metavar="PATH", help="open the Disk explorer on PATH (used by the Explorer right-click entry)")
    parser.add_argument("--tray", action="store_true", help="start hidden in the notification area (used by 'Start with Windows')")
    args = parser.parse_args(argv)

    if args.check or args.clean_safe:  # scheduled-task modes: no window, exit when done
        from . import automation
        result = automation.run_check() if args.check else automation.run_clean_safe()
        if sys.stdout:
            print(result)
        return

    open_path = os.path.abspath(args.open) if args.open and os.path.isdir(args.open) else None
    if not args.browser:
        from . import tray
        if args.dock:
            tray.CLASS_NAME = 'SpaceSweepDockLabTray'
            tray.MUTEX_NAME = 'Local\\SpaceSweep.DockLabInstance'
        # Already running (maybe hidden in the tray)? Hand over to it and quit.
        if not tray.single_instance('dock' if args.dock else ("open:" + open_path if open_path else "show")):
            return
    api = Api()
    api._dock_mode = args.dock
    api._startup_path = open_path
    if not args.browser:
        try:
            import webview
        except ImportError:
            print("pywebview no está instalado; abriendo en el navegador. / pywebview missing; using the browser.")
        else:
            window = webview.create_window(
                APP_NAME + (' · Dock Lab' if args.dock else ''), os.path.join(ui_dir(), "index.html"), js_api=api,
                width=1240, height=820, min_size=(940, 620), background_color="#0f1115", hidden=args.tray,
            )
            api._window = window
            desktop = Desktop(api, window)
            try:
                webview.start(desktop.start, debug=args.debug)
                desktop.stop()
                return
            except Exception as exc:  # e.g. WebView2 runtime missing
                api._window = None
                print(f"No se pudo abrir la ventana ({exc}); usando el navegador.")

    from .server import serve
    serve(api, ui_dir(), port=args.port, open_browser=not args.no_open)


if __name__ == "__main__":
    main()
