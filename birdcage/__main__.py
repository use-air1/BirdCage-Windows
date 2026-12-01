import atexit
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
    if getattr(sys, "frozen", False):
        args = " ".join(f'"{a}"' for a in sys.argv[1:])
    else:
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

    from PySide6.QtCore import QAbstractNativeEventFilter
    from PySide6.QtWidgets import QApplication
    from .ui.controller import AppController
    from .ui.styles import DARK_STYLESHEET
    from .ui.tray_icon import make_tray_icon

    app = QApplication(sys.argv)
    app.setApplicationName("Birdcage")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(make_tray_icon(True))
    app.setStyleSheet(DARK_STYLESHEET)

    controller = AppController(app)

    # Cleanly unblock Windows hosts on shutdown / restart / logoff so the PC never boots stuck
    app.commitDataRequest.connect(controller.on_system_shutdown)
    app.aboutToQuit.connect(controller.on_system_shutdown)
    atexit.register(controller.on_system_shutdown)

    shutdown_filter = None
    if sys.platform == "win32":
        from ctypes import wintypes

        WM_QUERYENDSESSION = 0x0011
        WM_ENDSESSION = 0x0016

        class _WindowsShutdownFilter(QAbstractNativeEventFilter):
            def nativeEventFilter(self, event_type, message):
                if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                    try:
                        msg = wintypes.MSG.from_address(int(message))
                        if msg.message in (WM_QUERYENDSESSION, WM_ENDSESSION):
                            controller.on_system_shutdown()
                    except Exception:
                        pass
                return False, 0

        shutdown_filter = _WindowsShutdownFilter()
        app.installNativeEventFilter(shutdown_filter)

    controller.popover.show_near_tray()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
