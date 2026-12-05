"""Notification-area (tray) icon with a menu and balloon notifications, through ctypes only.

Runs its own hidden window and message loop in a background thread. The same hidden window is how a
second SpaceSweep instance hands over to the running one (single_instance / WM_COPYDATA), so double-
clicking the shortcut while SpaceSweep sits in the tray just shows the window.
"""

import ctypes
import sys
import threading
from ctypes import wintypes

from . import APP_NAME, winapi

CLASS_NAME = "SpaceSweepTray"
MUTEX_NAME = "Local\\SpaceSweep.SingleInstance"

WM_USER, WM_APP = 0x0400, 0x8000
WM_TRAY = WM_APP + 1
WM_DESTROY, WM_CLOSE, WM_COMMAND, WM_COPYDATA, WM_NULL = 0x0002, 0x0010, 0x0111, 0x004A, 0x0000
WM_LBUTTONUP, WM_RBUTTONUP, WM_CONTEXTMENU, WM_LBUTTONDBLCLK = 0x0202, 0x0205, 0x007B, 0x0203
NIN_SELECT, NIN_KEYSELECT, NIN_BALLOONUSERCLICK = WM_USER, WM_USER + 1, WM_USER + 5
NIM_ADD, NIM_MODIFY, NIM_DELETE, NIM_SETVERSION = 0, 1, 2, 4
NIF_MESSAGE, NIF_ICON, NIF_TIP, NIF_INFO, NIF_SHOWTIP = 0x1, 0x2, 0x4, 0x10, 0x80
NIIF_USER, NIIF_LARGE_ICON = 0x4, 0x20
MF_STRING, MF_SEPARATOR, MF_CHECKED = 0x0, 0x800, 0x8
TPM_RIGHTBUTTON, TPM_RETURNCMD = 0x2, 0x100

MENU = {"es": {"open": "Abrir SpaceSweep", "usb": "Discos USB", "clean": "Limpieza", "startup": "Iniciar con Windows",
               "quit": "Salir"},
        "en": {"open": "Open SpaceSweep", "usb": "USB disks", "clean": "Cleanup", "startup": "Start with Windows",
               "quit": "Quit"}}
CMD_OPEN, CMD_USB, CMD_CLEAN, CMD_STARTUP, CMD_QUIT = 1, 2, 3, 4, 9

if winapi.IS_WINDOWS:
    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _sh = ctypes.WinDLL("shell32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    class WNDCLASSEXW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
                    ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
                    ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                    ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HICON)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                    ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                    ("szTip", wintypes.WCHAR * 128), ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                    ("szInfo", wintypes.WCHAR * 256), ("uVersion", wintypes.UINT), ("szInfoTitle", wintypes.WCHAR * 64),
                    ("dwInfoFlags", wintypes.DWORD), ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wintypes.HICON)]

    class COPYDATASTRUCT(ctypes.Structure):
        _fields_ = [("dwData", ctypes.c_size_t), ("cbData", wintypes.DWORD), ("lpData", ctypes.c_void_p)]

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    _u32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _u32.DefWindowProcW.restype = LRESULT
    _u32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                     wintypes.HINSTANCE, wintypes.LPVOID]
    _u32.CreateWindowExW.restype = wintypes.HWND
    _u32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    _u32.FindWindowW.restype = wintypes.HWND
    _u32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _u32.SendMessageW.restype = LRESULT
    _u32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _u32.CreatePopupMenu.restype = wintypes.HMENU
    _u32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
    _u32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    wintypes.HWND, ctypes.c_void_p]
    _u32.DestroyMenu.argtypes = [wintypes.HMENU]
    _u32.SetForegroundWindow.argtypes = [wintypes.HWND]
    _u32.DestroyWindow.argtypes = [wintypes.HWND]
    _u32.GetMessageW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.UINT]
    _u32.TranslateMessage.argtypes = [ctypes.c_void_p]
    _u32.DispatchMessageW.argtypes = [ctypes.c_void_p]
    _sh.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    _sh.ExtractIconExW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, ctypes.POINTER(wintypes.HICON),
                                   ctypes.POINTER(wintypes.HICON), wintypes.UINT]
    _k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    _k32.CreateMutexW.restype = wintypes.HANDLE
    _k32.GetModuleHandleW.restype = wintypes.HMODULE


# ---------------------------------------------------------------- single instance

_mutex = None


def single_instance(message="show"):
    """True if this is the only SpaceSweep window. Otherwise hand `message` to the running one and return False."""
    global _mutex
    if not winapi.IS_WINDOWS:
        return True
    _mutex = _k32.CreateMutexW(None, False, MUTEX_NAME)
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return True
    hwnd = _u32.FindWindowW(CLASS_NAME, None)
    if not hwnd:
        return True  # the other instance has no tray (yet): don't block the user
    data = ctypes.create_unicode_buffer(message)
    cds = COPYDATASTRUCT(1, ctypes.sizeof(data), ctypes.cast(data, ctypes.c_void_p))
    _u32.SendMessageW(hwnd, WM_COPYDATA, 0, ctypes.addressof(cds))
    return False


# ---------------------------------------------------------------- the icon

def _icons():
    large, small = wintypes.HICON(), wintypes.HICON()
    _sh.ExtractIconExW(sys.executable, 0, ctypes.byref(large), ctypes.byref(small), 1)
    if not small:
        small = large = wintypes.HICON(_u32.LoadIconW(None, ctypes.c_void_p(32512)))  # IDI_APPLICATION
    return large, small


class Tray(threading.Thread):
    """Callbacks: on_open(page or None), on_quit(), on_startup(bool) -> bool, startup_state() -> bool,
    on_message(str) for WM_COPYDATA from a second instance, lang() -> "es" | "en"."""

    def __init__(self, on_open, on_quit, on_startup, startup_state, on_message, lang):
        super().__init__(daemon=True, name="spacesweep-tray")
        self.on_open, self.on_quit, self.on_startup = on_open, on_quit, on_startup
        self.startup_state, self.on_message, self.lang = startup_state, on_message, lang
        self.hwnd = None
        self.ready = threading.Event()
        self.balloon_page = None
        self.tip = APP_NAME
        self._proc = WNDPROC(self._wndproc)  # keep a reference: ctypes callbacks must outlive the window

    # -- public, thread-safe
    def notify(self, title, body, page=None):
        if not self.ready.wait(5) or not self.hwnd:
            return False
        self.balloon_page = page
        nid = self._nid(NIF_INFO)
        nid.szInfoTitle = title[:63]
        nid.szInfo = body[:255]
        nid.dwInfoFlags = NIIF_USER | NIIF_LARGE_ICON
        nid.hBalloonIcon = self.large
        return bool(_sh.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))

    def set_tooltip(self, tip):
        self.tip = tip[:127]
        if self.hwnd:
            nid = self._nid(NIF_TIP | NIF_SHOWTIP)
            _sh.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def stop(self):
        if self.hwnd:
            _u32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)

    # -- window thread
    def _nid(self, flags):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = flags
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = self.small
        nid.szTip = self.tip
        return nid

    def _add(self):
        nid = self._nid(NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP)
        _sh.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
        nid.uVersion = 4  # NOTIFYICON_VERSION_4
        _sh.Shell_NotifyIconW(NIM_SETVERSION, ctypes.byref(nid))

    def _menu(self):
        txt = MENU.get(self.lang(), MENU["en"])
        menu = _u32.CreatePopupMenu()
        _u32.AppendMenuW(menu, MF_STRING, CMD_OPEN, txt["open"])
        _u32.AppendMenuW(menu, MF_STRING, CMD_USB, txt["usb"])
        _u32.AppendMenuW(menu, MF_STRING, CMD_CLEAN, txt["clean"])
        _u32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        _u32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if self.startup_state() else 0), CMD_STARTUP, txt["startup"])
        _u32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        _u32.AppendMenuW(menu, MF_STRING, CMD_QUIT, txt["quit"])
        pt = POINT()
        _u32.GetCursorPos(ctypes.byref(pt))
        _u32.SetForegroundWindow(self.hwnd)
        cmd = _u32.TrackPopupMenu(menu, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, self.hwnd, None)
        _u32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        _u32.DestroyMenu(menu)
        self._run_cmd(cmd)

    def _run_cmd(self, cmd):
        try:
            if cmd == CMD_OPEN:
                self.on_open(None)
            elif cmd == CMD_USB:
                self.on_open("usb")
            elif cmd == CMD_CLEAN:
                self.on_open("cleanup")
            elif cmd == CMD_STARTUP:
                self.on_startup(not self.startup_state())
            elif cmd == CMD_QUIT:
                self.on_quit()
        except Exception:
            pass

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TRAY:
                event = lparam & 0xFFFF
                if event in (WM_LBUTTONUP, NIN_SELECT, NIN_KEYSELECT, WM_LBUTTONDBLCLK):
                    self.on_open(None)
                elif event in (WM_RBUTTONUP, WM_CONTEXTMENU):
                    self._menu()
                elif event == NIN_BALLOONUSERCLICK:
                    self.on_open(self.balloon_page)
                return 0
            if msg == self.taskbar_created:  # Explorer restarted: put the icon back
                self._add()
                return 0
            if msg == WM_COPYDATA:
                cds = ctypes.cast(lparam, ctypes.POINTER(COPYDATASTRUCT)).contents
                self.on_message(ctypes.wstring_at(cds.lpData, cds.cbData // 2).rstrip("\0"))
                return 1
            if msg == WM_CLOSE:
                _u32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                _sh.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self._nid(0)))
                _u32.PostQuitMessage(0)
                return 0
        except Exception:
            pass
        return _u32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def run(self):
        try:
            hinst = _k32.GetModuleHandleW(None)
            self.large, self.small = _icons()
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.lpfnWndProc = self._proc
            wc.hInstance = hinst
            wc.lpszClassName = CLASS_NAME
            _u32.RegisterClassExW(ctypes.byref(wc))
            self.taskbar_created = _u32.RegisterWindowMessageW("TaskbarCreated")
            # A hidden top-level window (not message-only) so it receives TaskbarCreated and session-end messages.
            self.hwnd = _u32.CreateWindowExW(0, CLASS_NAME, APP_NAME, 0, 0, 0, 0, 0, None, None, hinst, None)
            self._add()
        finally:
            self.ready.set()
        msg = wintypes.MSG()
        while _u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            _u32.TranslateMessage(ctypes.byref(msg))
            _u32.DispatchMessageW(ctypes.byref(msg))
        self.hwnd = None
