from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.state_store import format_countdown, format_short_duration


class TrayPopover(QWidget):
    """Taskbar-anchored dark popover mirroring the macOS Birdcage menu bar popover."""

    def __init__(self, controller):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.controller = controller
        self.setFixedWidth(366)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)

        self.card = QFrame()
        self.card.setObjectName("PopoverCard")
        outer.addWidget(self.card)

        root = QVBoxLayout(self.card)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(10)

        self.dot = QLabel("●")
        self.dot.setFixedWidth(16)
        self.dot.setAlignment(Qt.AlignCenter)
        header.addWidget(self.dot)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        self.title_lbl = QLabel("Birdcage")
        self.title_lbl.setStyleSheet("font-size: 15px; font-weight: 700; background: transparent;")
        self.subtitle_lbl = QLabel("")
        self.subtitle_lbl.setObjectName("Muted")
        self.subtitle_lbl.setStyleSheet("font-size: 11.5px; background: transparent;")
        title_col.addWidget(self.title_lbl)
        title_col.addWidget(self.subtitle_lbl)
        header.addLayout(title_col, 1)

        self.badge = QLabel("OPEN")
        self.badge.setAlignment(Qt.AlignCenter)
        header.addWidget(self.badge)
        root.addLayout(header)

        self.primary_btn = QPushButton()
        self.primary_btn.setCursor(Qt.PointingHandCursor)
        self.primary_btn.clicked.connect(self._on_primary_clicked)
        root.addWidget(self.primary_btn)

        self.banner_frame = QFrame()
        self.banner_frame.setVisible(False)
        banner_lay = QHBoxLayout(self.banner_frame)
        banner_lay.setContentsMargins(10, 8, 10, 8)
        self.banner_lbl = QLabel("")
        self.banner_lbl.setWordWrap(True)
        self.banner_lbl.setStyleSheet("background: transparent; font-size: 12px;")
        banner_lay.addWidget(self.banner_lbl, 1)
        root.addWidget(self.banner_frame)

        root.addWidget(self._divider())

        goals_hdr = QHBoxLayout()
        g_title = QLabel("TODAY'S GOALS")
        g_title.setObjectName("SectionTitle")
        goals_hdr.addWidget(g_title)
        goals_hdr.addStretch()
        self.clear_done_btn = QPushButton("Clear done")
        self.clear_done_btn.setObjectName("SubtleBtn")
        self.clear_done_btn.setCursor(Qt.PointingHandCursor)
        self.clear_done_btn.clicked.connect(self.controller.clear_completed_goals)
        goals_hdr.addWidget(self.clear_done_btn)
        root.addLayout(goals_hdr)

        add_row = QHBoxLayout()
        add_row.setSpacing(6)
        self.goal_input = QLineEdit()
        self.goal_input.setPlaceholderText("Add a goal for today...")
        self.goal_input.returnPressed.connect(self._add_goal)
        add_row.addWidget(self.goal_input, 1)
        add_btn = QPushButton("+")
        add_btn.setFixedWidth(34)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._add_goal)
        add_row.addWidget(add_btn)
        root.addLayout(add_row)

        self.goals_scroll = QScrollArea()
        self.goals_scroll.setWidgetResizable(True)
        self.goals_scroll.setMaximumHeight(165)
        self.goals_container = QWidget()
        self.goals_container.setStyleSheet("background: transparent;")
        self.goals_layout = QVBoxLayout(self.goals_container)
        self.goals_layout.setContentsMargins(0, 0, 0, 0)
        self.goals_layout.setSpacing(4)
        self.goals_scroll.setWidget(self.goals_container)
        root.addWidget(self.goals_scroll)

        root.addWidget(self._divider())

        stats_title = QLabel("TODAY'S SCOREBOARD")
        stats_title.setObjectName("SectionTitle")
        root.addWidget(stats_title)

        stats_grid = QGridLayout()
        stats_grid.setSpacing(8)
        self.stat_focus = self._make_stat_tile("0s", "Focused")
        self.stat_peeks = self._make_stat_tile("0", "Peeks")
        self.stat_defeated = self._make_stat_tile("0", "Defeated")
        self.stat_unblocks = self._make_stat_tile("0", "Unblocks")
        stats_grid.addWidget(self.stat_focus[0], 0, 0)
        stats_grid.addWidget(self.stat_peeks[0], 0, 1)
        stats_grid.addWidget(self.stat_defeated[0], 0, 2)
        stats_grid.addWidget(self.stat_unblocks[0], 0, 3)
        root.addLayout(stats_grid)

        root.addWidget(self._divider())

        footer = QHBoxLayout()
        footer.setSpacing(6)

        self.autostart_btn = QPushButton("Auto-Start: Off")
        self.autostart_btn.setObjectName("SubtleBtn")
        self.autostart_btn.setCursor(Qt.PointingHandCursor)
        self.autostart_btn.setToolTip("Run Birdcage automatically at Windows login (elevated, zero UAC prompts)")
        self.autostart_btn.clicked.connect(self.controller.toggle_autostart)
        footer.addWidget(self.autostart_btn)

        self.preview_btn = QPushButton("Blocked Page")
        self.preview_btn.setObjectName("SubtleBtn")
        self.preview_btn.setCursor(Qt.PointingHandCursor)
        self.preview_btn.clicked.connect(self.controller.open_blocked_page)
        footer.addWidget(self.preview_btn)

        footer.addStretch()

        self.quit_btn = QPushButton("Quit")
        self.quit_btn.setObjectName("SubtleBtn")
        self.quit_btn.setCursor(Qt.PointingHandCursor)
        self.quit_btn.clicked.connect(self.controller.request_quit)
        footer.addWidget(self.quit_btn)

        root.addLayout(footer)

        self.controller.stateChanged.connect(self.refresh)
        self.refresh()

    @staticmethod
    def _divider() -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("background-color: #252530; max-height: 1px; border: none;")
        return line

    @staticmethod
    def _make_stat_tile(value: str, label: str):
        box = QFrame()
        box.setObjectName("Card")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(2)
        v_lbl = QLabel(value)
        v_lbl.setAlignment(Qt.AlignCenter)
        v_lbl.setStyleSheet("font-size: 14px; font-weight: 700; background: transparent;")
        l_lbl = QLabel(label)
        l_lbl.setObjectName("Muted")
        l_lbl.setAlignment(Qt.AlignCenter)
        l_lbl.setStyleSheet("font-size: 10.5px; background: transparent;")
        lay.addWidget(v_lbl)
        lay.addWidget(l_lbl)
        return box, v_lbl

    def _on_primary_clicked(self) -> None:
        if self.controller.is_blocked:
            self.hide()
            self.controller.open_gauntlet()
        else:
            self.controller.block_now()

    def _add_goal(self) -> None:
        text = self.goal_input.text().strip()
        if text:
            self.controller.add_goal(text)
            self.goal_input.clear()

    def show_near_tray(self) -> None:
        self.refresh()
        self.adjustSize()
        screen = QGuiApplication.primaryScreen().availableGeometry()
        x = screen.right() - self.width() - 12
        y = screen.bottom() - self.height() - 12
        self.move(QPoint(x, y))
        self.show()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, event):
        if event.type() == QEvent.ActivationChange and not self.isActiveWindow():
            self.hide()
        super().changeEvent(event)

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def refresh(self) -> None:
        blocked = self.controller.is_blocked
        busy = self.controller.is_busy

        if blocked:
            self.dot.setStyleSheet("color: #22c55e; font-size: 13px; background: transparent;")
            self.badge.setText("CAGED")
            self.badge.setStyleSheet(
                "color: #22c55e; background-color: rgba(34, 197, 94, 0.16); "
                "border-radius: 9px; padding: 3px 9px; font-size: 10.5px; font-weight: 800;"
            )
            elapsed = format_short_duration(self.controller.store.current_session_duration())
            self.subtitle_lbl.setText(f"Socials blocked (X, IG, FB, TikTok) · {elapsed}")
            self.primary_btn.setText("Unblock Socials (Walk of Shame)...")
            self.primary_btn.setObjectName("RedOutline")
            self.quit_btn.setToolTip("Disabled while X is caged. Face the Walk of Shame.")
        else:
            self.dot.setStyleSheet("color: #f97316; font-size: 13px; background: transparent;")
            self.badge.setText("OPEN")
            self.badge.setStyleSheet(
                "color: #f97316; background-color: rgba(249, 115, 22, 0.16); "
                "border-radius: 9px; padding: 3px 9px; font-size: 10.5px; font-weight: 800;"
            )
            rem = self.controller.relock_remaining_seconds()
            if rem is not None and rem > 0:
                self.subtitle_lbl.setText(f"Pass active · auto-relocks in {format_countdown(rem)}")
            else:
                self.subtitle_lbl.setText("Socials are currently unblocked")
            self.primary_btn.setText("Locking Socials..." if busy else "Lock Socials Now")
            self.primary_btn.setObjectName("GreenPrimary")
            self.quit_btn.setToolTip("Quit Birdcage")

        self.primary_btn.setEnabled(not busy)
        self.primary_btn.style().unpolish(self.primary_btn)
        self.primary_btn.style().polish(self.primary_btn)

        banner = self.controller.status_banner
        if banner:
            kind, text = banner
            name_map = {
                "info": "InfoBanner",
                "success": "SuccessBanner",
                "warning": "WarningBanner",
                "error": "ErrorBanner",
            }
            self.banner_frame.setObjectName(name_map.get(kind, "InfoBanner"))
            self.banner_frame.style().unpolish(self.banner_frame)
            self.banner_frame.style().polish(self.banner_frame)
            self.banner_lbl.setText(text)
            self.banner_frame.setVisible(True)
        else:
            self.banner_frame.setVisible(False)

        while self.goals_layout.count():
            item = self.goals_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        snap = self.controller.store.snapshot(is_blocked=blocked)
        has_done = any(g.done for g in snap.goals)
        self.clear_done_btn.setVisible(has_done)

        if not snap.goals:
            empty = QLabel("No goals yet. Write down what actually matters today.")
            empty.setObjectName("Muted")
            empty.setWordWrap(True)
            empty.setStyleSheet("padding: 6px 2px; font-size: 12px; background: transparent;")
            self.goals_layout.addWidget(empty)
        else:
            for g in snap.goals:
                row = QWidget()
                row.setStyleSheet("background: transparent;")
                rl = QHBoxLayout(row)
                rl.setContentsMargins(2, 2, 2, 2)
                rl.setSpacing(6)

                cb = QCheckBox(g.text)
                cb.setChecked(g.done)
                if g.done:
                    cb.setStyleSheet("text-decoration: line-through; color: #7f7f8c; background: transparent;")
                else:
                    cb.setStyleSheet("background: transparent;")
                cb.toggled.connect(lambda _checked, gid=g.id: self.controller.toggle_goal(gid))
                rl.addWidget(cb, 1)

                del_btn = QPushButton("×")
                del_btn.setObjectName("SubtleBtn")
                del_btn.setFixedSize(22, 22)
                del_btn.setCursor(Qt.PointingHandCursor)
                del_btn.clicked.connect(lambda _=False, gid=g.id: self.controller.remove_goal(gid))
                rl.addWidget(del_btn)
                self.goals_layout.addWidget(row)

        self.stat_focus[1].setText(format_short_duration(snap.current_focus_seconds()))
        self.stat_peeks[1].setText(str(snap.stats.peeks_blocked))
        self.stat_defeated[1].setText(str(snap.stats.unblock_attempts_abandoned))
        self.stat_unblocks[1].setText(str(snap.stats.unblocks_completed))

        if self.controller.is_autostart_installed:
            self.autostart_btn.setText("Auto-Start: On")
            self.autostart_btn.setStyleSheet("color: #22c55e; background: transparent; border: none;")
        else:
            self.autostart_btn.setText("Auto-Start: Off")
            self.autostart_btn.setStyleSheet("")
