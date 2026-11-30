import ctypes
import sys


def is_admin() -> bool:
    if sys.platform != "win32":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_elevated() -> bool:
    if sys.platform != "win32":
        return False
    args = " ".join(f'"{a}"' for a in ["-m", "birdcage"] + sys.argv[1:])
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, args, None, 1)
    return rc > 32


def acquire_single_instance_mutex():
    if sys.platform != "win32":
        return True
    kernel32 = ctypes.windll.kernel32
    mutex = kernel32.CreateMutexW(None, False, "Local\\BirdcageWindowsSingleInstance")
    ERROR_ALREADY_EXISTS = 183
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        return None
    return mutex


def main() -> int:
    if sys.platform == "win32" and "--no-elevate" not in sys.argv and not is_admin():
        if relaunch_elevated():
            return 0

    mutex = acquire_single_instance_mutex()
    if mutex is None:
        return 0

    from PySide6.QtWidgets import QApplication
    from .ui.controller import AppController
    from .ui.styles import DARK_STYLESHEET

    app = QApplication(sys.argv)
    app.setApplicationName("Birdcage")
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(DARK_STYLESHEET)

    controller = AppController(app)
    controller.popover.show_near_tray()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
