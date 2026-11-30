from datetime import datetime, timezone
from typing import Optional, Tuple
import webbrowser

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from ..core import roasts
from ..core.blocked_page_server import BlockedPageServer
from ..core.browser_watchdog import BrowserWatchdog
from ..core.hosts_blocker import HostsBlocker, HostsBlockerError
from ..core.state_store import StateStore, format_countdown
from .gauntlet import UnblockGauntletWindow
from .popover import TrayPopover
from .tray_icon import make_tray_icon


class AppController(QObject):
    stateChanged = Signal()
    _peekCaught = Signal(int)
    _goalToggledExternal = Signal(str)

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.store = StateStore()
        self.hosts_blocker = HostsBlocker()
        self.watchdog = BrowserWatchdog()

        self.is_blocked: bool = self.hosts_blocker.is_currently_blocked()
        self.is_autostart_installed: bool = self.hosts_blocker.is_autostart_installed()
        self.is_busy: bool = False
        self.status_banner: Optional[Tuple[str, str]] = None
        self.gauntlet: Optional[UnblockGauntletWindow] = None

        self._peekCaught.connect(self._handle_peek_on_main)
        self._goalToggledExternal.connect(self._handle_goal_toggle_on_main)

        self.page_server = BlockedPageServer(
            snapshot_provider=lambda: self.store.snapshot(is_blocked=self.is_blocked),
            on_toggle_goal=lambda gid: self._goalToggledExternal.emit(gid),
        )
        try:
            self.page_server.start(preferred_port=48912)
        except Exception:
            pass

        if self.is_blocked:
            self.store.record_block_started()
            self._start_watchdog()

        self.tray = QSystemTrayIcon(make_tray_icon(self.is_blocked), self.app)
        self.tray.activated.connect(self._on_tray_activated)
        self._build_tray_menu()
        self.tray.show()

        self.popover = TrayPopover(self)

        self.tick_timer = QTimer(self)
        self.tick_timer.timeout.connect(self._on_tick)
        self.tick_timer.start(1000)

        self._update_tray_appearance()

    @property
    def blocked_page_url(self) -> str:
        return self.page_server.blocked_url

    def _build_tray_menu(self) -> None:
        menu = QMenu()
        self.act_open = menu.addAction("Open Birdcage")
        self.act_open.triggered.connect(lambda: self.popover.show_near_tray())
        self.act_toggle = menu.addAction("Lock Socials Now")
        self.act_toggle.triggered.connect(self._tray_toggle_action)
        menu.addSeparator()
        self.act_quit = menu.addAction("Quit")
        self.act_quit.triggered.connect(self.request_quit)
        self.tray.setContextMenu(menu)

    def _tray_toggle_action(self) -> None:
        if self.is_blocked:
            self.open_gauntlet()
        else:
            self.block_now()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.popover.isVisible():
                self.popover.hide()
            else:
                self.popover.show_near_tray()

    def _update_tray_appearance(self) -> None:
        self.tray.setIcon(make_tray_icon(self.is_blocked))
        rem = self.relock_remaining_seconds()
        if self.is_blocked:
            self.tray.setToolTip("Birdcage — Socials are CAGED")
            self.act_toggle.setText("Unblock Socials (Walk of Shame)...")
        elif rem is not None and rem > 0:
            self.tray.setToolTip(f"Birdcage — 15-min pass ({format_countdown(rem)} left)")
            self.act_toggle.setText("Lock Socials Now")
        else:
            self.tray.setToolTip("Birdcage — Socials are OPEN")
            self.act_toggle.setText("Lock Socials Now")

    def _start_watchdog(self) -> None:
        self.watchdog.start(
            redirect_url_provider=lambda: self.blocked_page_url,
            on_redirected=lambda count: self._peekCaught.emit(count),
        )

    def _handle_peek_on_main(self, count: int) -> None:
        self.store.record_peek_blocked(count)
        self.stateChanged.emit()

    def _handle_goal_toggle_on_main(self, goal_id: str) -> None:
        self.store.toggle_goal(goal_id)
        self.stateChanged.emit()

    def relock_remaining_seconds(self) -> Optional[float]:
        if self.is_blocked or self.store.relock_at is None:
            return None
        rem = (self.store.relock_at - datetime.now(timezone.utc)).total_seconds()
        return max(0.0, rem)

    def _on_tick(self) -> None:
        if not self.is_blocked and self.store.relock_at is not None:
            if datetime.now(timezone.utc) >= self.store.relock_at:
                self.block_now(auto_relock=True)
                return

        self._update_tray_appearance()
        if self.popover.isVisible():
            self.stateChanged.emit()

    def block_now(self, auto_relock: bool = False) -> None:
        if self.is_busy:
            return
        self.is_busy = True
        self.status_banner = None
        self.stateChanged.emit()
        try:
            self.hosts_blocker.set_blocked(True)
            self.is_blocked = True
            self.store.record_block_started()
            self._start_watchdog()
            msg = (
                "15-minute pass expired. X is back in the cage."
                if auto_relock
                else "Socials are in the cage. Go crush your goals."
            )
            self.status_banner = ("success", msg)
            if auto_relock:
                self.tray.showMessage("Birdcage", msg, QSystemTrayIcon.Information, 3500)
        except HostsBlockerError as exc:
            self.status_banner = ("error", str(exc))
        finally:
            self.is_busy = False
            self._update_tray_appearance()
            self.stateChanged.emit()

    def complete_unblock(self, relock_after: Optional[float] = None) -> Tuple[bool, Optional[str]]:
        if self.is_busy:
            return False, "Busy."
        self.is_busy = True
        try:
            self.hosts_blocker.set_blocked(False)
            self.is_blocked = False
            self.watchdog.stop()
            self.store.record_unblock_completed(relock_after=relock_after)
            if relock_after:
                self.status_banner = ("warning", "15-minute pass active. Auto-relocks when the timer hits zero.")
            else:
                self.status_banner = ("info", roasts.pick(roasts.PARTING_SHOTS))
            return True, None
        except HostsBlockerError as exc:
            return False, str(exc)
        finally:
            self.is_busy = False
            self._update_tray_appearance()
            self.stateChanged.emit()

    def open_gauntlet(self) -> None:
        if not self.is_blocked:
            return
        if self.gauntlet is not None:
            self.gauntlet.show()
            self.gauntlet.raise_()
            self.gauntlet.activateWindow()
            return
        self.gauntlet = UnblockGauntletWindow(self)
        self.gauntlet.show()
        self.gauntlet.raise_()
        self.gauntlet.activateWindow()

    def record_gauntlet_abandoned(self) -> None:
        self.store.record_unblock_attempt_abandoned()
        self.status_banner = ("success", roasts.pick(roasts.BAILOUT_PRAISE))
        self.stateChanged.emit()

    def on_gauntlet_closed(self) -> None:
        self.gauntlet = None

    def add_goal(self, text: str) -> None:
        self.store.add_goal(text)
        self.stateChanged.emit()

    def toggle_goal(self, goal_id: str) -> None:
        self.store.toggle_goal(goal_id)
        self.stateChanged.emit()

    def remove_goal(self, goal_id: str) -> None:
        self.store.remove_goal(goal_id)
        self.stateChanged.emit()

    def clear_completed_goals(self) -> None:
        self.store.clear_completed_goals()
        self.stateChanged.emit()

    def toggle_autostart(self) -> None:
        try:
            if self.is_autostart_installed:
                self.hosts_blocker.remove_autostart()
                self.is_autostart_installed = False
                self.status_banner = ("info", "Auto-start removed.")
            else:
                self.hosts_blocker.install_autostart()
                self.is_autostart_installed = True
                self.status_banner = ("success", "Elevated auto-start installed (zero UAC prompts at login).")
        except HostsBlockerError as exc:
            self.status_banner = ("error", str(exc))
        self.stateChanged.emit()

    def open_blocked_page(self) -> None:
        webbrowser.open(self.blocked_page_url)

    def request_quit(self) -> None:
        if self.is_blocked:
            QApplication.beep()
            self.status_banner = (
                "warning",
                "Quit? Nice try, coward. Unblock properly through the Walk of Shame.",
            )
            self.stateChanged.emit()
            self.popover.show_near_tray()
            return
        self.watchdog.stop()
        self.page_server.stop()
        self.tray.hide()
        self.app.quit()
