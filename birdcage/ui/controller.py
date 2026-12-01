from datetime import datetime, timezone
from typing import Optional, Tuple
import webbrowser

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from ..core import roasts
from ..core.blocked_page_server import BlockedPageServer
from ..core.browser_watchdog import BrowserWatchdog
from ..core.hosts_blocker import HostsBlocker, HostsBlockerError
from ..core.receipt import build_receipt_data
from ..core.state_store import StateStore, format_countdown
from .receipt_renderer import copy_shame_receipt_to_clipboard
from .gauntlet import UnblockGauntletWindow
from .popover import TrayPopover
from .tray_icon import make_tray_icon


class AppController(QObject):
    stateChanged = Signal()
    _peekCaught = Signal(int, str)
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

        # Install SYSTEM boot-time cleanup task so a PC restart/crash ALWAYS boots unblocked
        self.hosts_blocker.ensure_boot_cleanup_task()

        # If hosts is already blocked on startup, sync enabled_sites to what's actually in hosts
        if self.is_blocked:
            disk_sites = self.hosts_blocker.currently_blocked_sites()
            if disk_sites:
                self.store.set_enabled_sites(disk_sites)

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

        self.tray = QSystemTrayIcon(make_tray_icon(self.is_blocked, clown_mode=self.store.is_clown_mode()), self.app)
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
        self.act_toggle = menu.addAction("Lock Selected Sites Now")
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
        clown = self.store.is_clown_mode()
        self.tray.setIcon(make_tray_icon(self.is_blocked, clown_mode=clown))
        rem = self.relock_remaining_seconds()
        enabled = self.store.get_enabled_sites()
        if self.is_blocked:
            sites_label = ", ".join(enabled) if enabled else "Socials"
            self.tray.setToolTip(f"Birdcage — CAGED ({sites_label})")
            self.act_toggle.setText("Unblock Caged Sites (Walk of Shame)...")
        elif rem is not None and rem > 0:
            self.tray.setToolTip(f"Birdcage — 15-min pass ({format_countdown(rem)} left)")
            self.act_toggle.setText("Lock Selected Sites Now")
        else:
            self.tray.setToolTip("Birdcage — OPEN")
            self.act_toggle.setText("Lock Selected Sites Now")

    def _start_watchdog(self) -> None:
        self.watchdog.start(
            redirect_url_provider=lambda: self.blocked_page_url,
            on_redirected=lambda count, site: self._peekCaught.emit(count, site or ''),
            enabled_sites_provider=self.store.get_enabled_sites,
        )

    def _handle_peek_on_main(self, count: int, site: str) -> None:
        self.store.record_peek_blocked(count, site=site or None)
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
                if self.store.get_enabled_sites():
                    self.block_now(auto_relock=True)
                else:
                    self.store.relock_at = None
                return

        self._update_tray_appearance()
        if self.popover.isVisible():
            self.stateChanged.emit()

    def toggle_site(self, site: str) -> None:
        if self.is_busy:
            return
        enabled = self.store.get_enabled_sites()
        currently_on = site in enabled

        if self.is_blocked:
            if currently_on:
                # Anti-bypass: cannot uncheck an already-caged site without the Walk of Shame
                QApplication.beep()
                self.status_banner = (
                    "warning",
                    f"Nice try. You can't uncheck {site} while caged — survive the Walk of Shame first.",
                )
                self.stateChanged.emit()
                return
            # Adding an unchecked site to the active cage is allowed immediately
            self.is_busy = True
            self.stateChanged.emit()
            try:
                updated_sites = self.store.set_site_enabled(site, True)
                self.hosts_blocker.set_blocked(True, sites=updated_sites)
                self.status_banner = ("success", f"Added {site} to the active cage.")
            except HostsBlockerError as exc:
                self.store.set_site_enabled(site, False)
                self.status_banner = ("error", str(exc))
            finally:
                self.is_busy = False
                self._update_tray_appearance()
                self.stateChanged.emit()
            return

        # Unlocked: freely toggle sites on or off
        self.store.set_site_enabled(site, not currently_on)
        self.status_banner = None
        self._update_tray_appearance()
        self.stateChanged.emit()

    def block_now(self, auto_relock: bool = False) -> None:
        if self.is_busy:
            return
        selected_sites = self.store.get_enabled_sites()
        if not selected_sites:
            self.status_banner = ("warning", "Pick at least one site to cage first.")
            self.stateChanged.emit()
            return
        self.is_busy = True
        self.status_banner = None
        self.stateChanged.emit()
        try:
            self.hosts_blocker.ensure_boot_cleanup_task()
            self.hosts_blocker.set_blocked(True, sites=selected_sites)
            self.is_blocked = True
            self.store.record_block_started()
            self._start_watchdog()
            sites_str = ", ".join(selected_sites)
            msg = (
                f"15-minute pass expired. {sites_str} back in the cage."
                if auto_relock
                else f"{sites_str} caged. Go crush your goals."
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

    def complete_unblock(self, relock_after: Optional[float] = None, excuse: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        if self.is_busy:
            return False, "Busy."
        self.is_busy = True
        try:
            self.hosts_blocker.set_blocked(False)
            self.is_blocked = False
            self.watchdog.stop()
            self.store.record_unblock_completed(relock_after=relock_after, excuse=excuse)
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
        self.stateChanged.emit()
        self.gauntlet.show()
        self.gauntlet.raise_()
        self.gauntlet.activateWindow()

    def record_gauntlet_abandoned(self) -> None:
        self.store.record_unblock_attempt_abandoned()
        self.status_banner = ("success", roasts.pick(roasts.BAILOUT_PRAISE))
        self.stateChanged.emit()

    def on_gauntlet_closed(self) -> None:
        self.gauntlet = None
        self.stateChanged.emit()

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


    def copy_shame_receipt(self) -> None:
        snap = self.store.snapshot(is_blocked=self.is_blocked)
        data = build_receipt_data(snap)
        save_path = self.store.file_path.parent / "shame_receipt.png"
        copy_shame_receipt_to_clipboard(data, save_path=save_path)
        self.status_banner = (
            "success",
            f"Shame Receipt PNG copied to clipboard (Dignity: {data.dignity_score}/100 — {data.dignity_rank}).",
        )
        self.stateChanged.emit()

    def open_blocked_page(self) -> None:
        webbrowser.open(self.blocked_page_url)


    def on_system_shutdown(self, _manager=None) -> None:
        """Immediately clears Windows hosts on shutdown/restart/logoff so sites work on next boot."""
        try:
            self.hosts_blocker.clear_hosts_fast()
        except Exception:
            pass
        if self.is_blocked:
            try:
                self.watchdog.stop()
                self.is_blocked = False
                self.store.record_shutdown_unblock()
            except Exception:
                pass
        try:
            self.page_server.stop()
        except Exception:
            pass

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
