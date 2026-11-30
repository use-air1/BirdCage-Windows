import ctypes
from ctypes import wintypes
import re
import sys
import threading
import time
from typing import Callable, Dict, Optional

from .url_matcher import is_blocked_url

BROWSER_EXECUTABLES = {
    "chrome.exe",
    "msedge.exe",
    "brave.exe",
    "firefox.exe",
    "arc.exe",
    "opera.exe",
    "vivaldi.exe",
    "zen.exe",
    "chromium.exe",
}

_X_TITLE_PATTERNS = [
    # X / Twitter
    re.compile(r"\s/\sX(\s[-—–]\s.*)?$", re.IGNORECASE),
    re.compile(r"^X\.\s+It['’]s what['’]s happening", re.IGNORECASE),
    re.compile(r"^Log in to X\b", re.IGNORECASE),
    re.compile(r"\bon X:\s", re.IGNORECASE),
    re.compile(r"\bTwitter\s[-—–]\s(Google Chrome|Microsoft.*Edge|Brave|Mozilla Firefox|Arc|Vivaldi|Opera)", re.IGNORECASE),
    # Bare domain titles (all blocked socials)
    re.compile(r"^(https?://)?(www\.|m\.|mobile\.|pro\.|web\.|vm\.|vt\.|tweetdeck\.)?(x\.com|twitter\.com|instagram\.com|facebook\.com|fb\.com|tiktok\.com)\b", re.IGNORECASE),
    # Instagram
    re.compile(r"(^(\(\d+\+?\)\s+)?|\s[•|—–-]\s)Instagram(\s[-—–]\s.*)?$", re.IGNORECASE),
    re.compile(r"\bon Instagram:", re.IGNORECASE),
    # Facebook
    re.compile(r"(^(\(\d+\+?\)\s+)?|\s[|—–-]\s)Facebook(\s[-—–]\s.*)?$", re.IGNORECASE),
    re.compile(r"^Facebook\s[-—–]\s(log in|sign up)", re.IGNORECASE),
    # TikTok
    re.compile(r"(^(\(\d+\+?\)\s+)?|\s[|—–-]\s)TikTok(\s[-—–]\s.*)?$", re.IGNORECASE),
    re.compile(r"\bon TikTok\b", re.IGNORECASE),
]


def is_x_browser_title(title: str) -> bool:
    t = title.strip()
    if not t:
        return False
    if "Birdcage — X is blocked" in t:
        return False
    return any(pat.search(t) for pat in _X_TITLE_PATTERNS)


class BrowserWatchdog:
    """Watches active Windows browser tabs and redirects X/Twitter tabs to Birdcage's local blocked page."""

    def __init__(self, poll_interval: float = 0.9):
        self._poll_interval = poll_interval
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._redirect_url_provider: Optional[Callable[[], str]] = None
        self._on_redirected: Optional[Callable[[int], None]] = None
        self._cooldowns: Dict[int, float] = {}

    def start(
        self,
        redirect_url_provider: Callable[[], str],
        on_redirected: Callable[[int], None],
    ) -> None:
        self.stop()
        if sys.platform != "win32":
            return
        self._redirect_url_provider = redirect_url_provider
        self._on_redirected = on_redirected
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=1.5)
        self._thread = None

    def _run_loop(self) -> None:
        try:
            import uiautomation as auto  # type: ignore
            auto.InitializeUIAutomationInCurrentThread()
            has_uia = True
        except Exception:
            auto = None
            has_uia = False

        while not self._stop_event.is_set():
            try:
                self._sweep_once(auto if has_uia else None)
            except Exception:
                pass
            self._stop_event.wait(self._poll_interval)

    def _sweep_once(self, auto) -> None:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return

        now = time.monotonic()
        if now - self._cooldowns.get(hwnd, 0.0) < 2.5:
            return

        exe_name = self._get_process_name(hwnd)
        if not exe_name or exe_name.lower() not in BROWSER_EXECUTABLES:
            return

        title = self._get_window_title(hwnd)
        if "Birdcage — X is blocked" in title:
            return

        matched = is_x_browser_title(title)
        url_edit_ctrl = None

        if auto is not None:
            try:
                win_ctrl = auto.ControlFromHandle(hwnd)
                if win_ctrl is not None:
                    url_edit_ctrl = self._find_address_bar(win_ctrl)
                    if url_edit_ctrl is not None:
                        val_pat = url_edit_ctrl.GetValuePattern()
                        if val_pat is not None:
                            current_url = val_pat.Value or ""
                            if current_url.startswith("http://127.0.0.1:") and "/blocked" in current_url:
                                return
                            if is_blocked_url(current_url):
                                matched = True
            except Exception:
                pass

        if not matched:
            return

        redirect_url = self._redirect_url_provider() if self._redirect_url_provider else "http://127.0.0.1:48912/blocked"
        self._cooldowns[hwnd] = now
        self._redirect_active_tab(hwnd, redirect_url, url_edit_ctrl)
        if self._on_redirected:
            self._on_redirected(1)

    @staticmethod
    def _find_address_bar(win_ctrl):
        try:
            for name in (
                "Address and search bar",
                "Search with Google or enter address",
                "Search or enter address",
                "Address",
                "URL",
            ):
                ctrl = win_ctrl.EditControl(searchDepth=8, Name=name)
                if ctrl.Exists(0, 0):
                    return ctrl
        except Exception:
            pass
        return None

    @staticmethod
    def _redirect_active_tab(hwnd: int, redirect_url: str, url_edit_ctrl=None) -> None:
        if url_edit_ctrl is not None:
            try:
                url_edit_ctrl.SetFocus()
                val_pat = url_edit_ctrl.GetValuePattern()
                if val_pat is not None:
                    val_pat.SetValue(redirect_url)
                    BrowserWatchdog._send_vk(0x0D)  # VK_RETURN
                    return
            except Exception:
                pass

        try:
            BrowserWatchdog._send_ctrl_key(ord("L"))
            time.sleep(0.06)
            BrowserWatchdog._send_unicode_text(redirect_url)
            time.sleep(0.03)
            BrowserWatchdog._send_vk(0x0D)  # VK_RETURN
        except Exception:
            pass

    @staticmethod
    def _get_window_title(hwnd: int) -> str:
        user32 = ctypes.windll.user32
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value

    @staticmethod
    def _get_process_name(hwnd: int) -> str:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return ""
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not handle:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.DWORD(512)
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                return buf.value.rsplit("\\", 1)[-1]
            return ""
        finally:
            kernel32.CloseHandle(handle)

    @staticmethod
    def _send_vk(vk: int) -> None:
        user32 = ctypes.windll.user32
        KEYEVENTF_KEYUP = 0x0002
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)

    @staticmethod
    def _send_ctrl_key(vk: int) -> None:
        user32 = ctypes.windll.user32
        VK_CONTROL = 0x11
        KEYEVENTF_KEYUP = 0x0002
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)

    @staticmethod
    def _send_unicode_text(text: str) -> None:
        INPUT_KEYBOARD = 1
        KEYEVENTF_UNICODE = 0x0004
        KEYEVENTF_KEYUP = 0x0002

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
            ]

        class _INPUTunion(ctypes.Union):
            _fields_ = [("ki", KEYBDINPUT)]

        class INPUT(ctypes.Structure):
            _fields_ = [("type", wintypes.DWORD), ("union", _INPUTunion)]

        inputs = []
        for ch in text:
            code = ord(ch)
            down = INPUT(type=INPUT_KEYBOARD)
            down.union.ki = KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, None)
            up = INPUT(type=INPUT_KEYBOARD)
            up.union.ki = KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, None)
            inputs.extend([down, up])

        arr = (INPUT * len(inputs))(*inputs)
        ctypes.windll.user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
