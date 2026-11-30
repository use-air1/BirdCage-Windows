import html
import math
import random

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core import roasts
from ..core.math_challenge import MathChallenge
from ..core.state_store import format_short_duration
from .no_paste_edit import NoPasteTextEdit


class DodgeArena(QFrame):
    completed = Signal()
    statusChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setFixedSize(560, 210)
        self.setMouseTracking(True)

        self.clicks = 0
        self.target_clicks = 5
        self.dodges_left = 2

        self.btn = QPushButton(roasts.DODGE_BUTTON_LABELS[0], self)
        self.btn.setObjectName("RedPrimary")
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setFixedSize(142, 36)
        self.btn.clicked.connect(self._on_clicked)
        self.btn.setMouseTracking(True)
        self.btn.installEventFilter(self)
        self._place_random(initial=True)

    def _place_random(self, initial: bool = False) -> None:
        pad = 14
        max_x = self.width() - self.btn.width() - pad
        max_y = self.height() - self.btn.height() - pad
        if initial:
            self.btn.move(max_x // 2, max_y // 2)
            return
        cur = self.btn.pos()
        for _ in range(12):
            nx = random.randint(pad, max_x)
            ny = random.randint(pad, max_y)
            if math.hypot(nx - cur.x(), ny - cur.y()) > 120:
                self.btn.move(nx, ny)
                return
        self.btn.move(random.randint(pad, max_x), random.randint(pad, max_y))

    def _maybe_dodge(self, pos: QPoint) -> None:
        if self.clicks >= self.target_clicks or self.dodges_left <= 0:
            return
        center = self.btn.geometry().center()
        dist = math.hypot(pos.x() - center.x(), pos.y() - center.y())
        if dist < 78:
            self.dodges_left -= 1
            self._place_random()

    def mouseMoveEvent(self, event):
        self._maybe_dodge(event.position().toPoint())
        super().mouseMoveEvent(event)

    def eventFilter(self, obj, event):
        if obj is self.btn and event.type() in (QEvent.Enter, QEvent.MouseMove):
            if self.dodges_left > 0 and self.clicks < self.target_clicks:
                self.dodges_left -= 1
                self._place_random()
                return True
        return super().eventFilter(obj, event)

    def _on_clicked(self) -> None:
        self.clicks += 1
        taunt_idx = min(self.clicks, len(roasts.DODGE_TAUNTS) - 1)
        self.statusChanged.emit(roasts.DODGE_TAUNTS[taunt_idx])
        if self.clicks >= self.target_clicks:
            self.btn.setEnabled(False)
            self.btn.setText("Caught (5/5)")
            self.completed.emit()
        else:
            label_idx = min(self.clicks, len(roasts.DODGE_BUTTON_LABELS) - 1)
            self.btn.setText(roasts.DODGE_BUTTON_LABELS[label_idx])
            self.dodges_left = 2
            self._place_random()


class HoldButton(QPushButton):
    holdStarted = Signal()
    holdReleased = Signal()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self.holdStarted.emit()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.holdReleased.emit()
        super().mouseReleaseEvent(event)


class UnblockGauntletWindow(QWidget):
    """The 5-Stage Walk of Shame window."""

    def __init__(self, controller):
        super().__init__(None, Qt.Window)
        self.controller = controller
        self.setWindowTitle("Birdcage — Walk of Shame")
        self.setFixedSize(640, 650)

        self.stage = 1
        self.is_active_window = True
        self.completed_unblock = False

        self.stage1_remaining = 10
        self.selected_excuse = None

        self.target_confession = roasts.pick(roasts.CONFESSIONS)
        self.paste_attempts = 0

        self.dodge_done = False

        self.math_solved = 0
        self.current_math = MathChallenge.generate()

        self.hold_target = 15.0
        self.hold_elapsed = 0.0
        self.is_holding = False
        self.hold_completed = False

        self._build_ui()

        self.second_timer = QTimer(self)
        self.second_timer.timeout.connect(self._on_second_tick)
        self.second_timer.start(1000)

        self.hold_timer = QTimer(self)
        self.hold_timer.timeout.connect(self._on_hold_tick)
        self.hold_timer.start(50)

        self.controller.store.record_unblock_attempt_started()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        top = QFrame()
        top.setStyleSheet("background-color: #16161c; border-bottom: 1px solid #262630;")
        top_lay = QHBoxLayout(top)
        top_lay.setContentsMargins(22, 14, 22, 14)

        self.stage_badge = QLabel("STAGE 1 OF 5")
        self.stage_badge.setStyleSheet(
            "color: #fca5a5; background-color: rgba(239, 68, 68, 0.16); "
            "border: 1px solid rgba(239, 68, 68, 0.35); border-radius: 10px; "
            "padding: 3px 10px; font-size: 11px; font-weight: 800;"
        )
        top_lay.addWidget(self.stage_badge)

        self.stage_title = QLabel("Confront Your Goals")
        self.stage_title.setStyleSheet("font-size: 15px; font-weight: 700; margin-left: 8px; background: transparent;")
        top_lay.addWidget(self.stage_title)
        top_lay.addStretch()

        self.window_pause_lbl = QLabel("")
        self.window_pause_lbl.setStyleSheet("color: #f59e0b; font-size: 11.5px; font-weight: 600; background: transparent;")
        top_lay.addWidget(self.window_pause_lbl)
        root.addWidget(top)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_stage1())
        self.stack.addWidget(self._build_stage2())
        self.stack.addWidget(self._build_stage3())
        self.stack.addWidget(self._build_stage4())
        self.stack.addWidget(self._build_stage5())
        root.addWidget(self.stack, 1)

        footer = QFrame()
        footer.setStyleSheet("background-color: #16161c; border-top: 1px solid #262630;")
        f_lay = QHBoxLayout(footer)
        f_lay.setContentsMargins(22, 14, 22, 14)

        bail_btn = QPushButton("Never Mind — Back To Work")
        bail_btn.setObjectName("GreenPrimary")
        bail_btn.setCursor(Qt.PointingHandCursor)
        bail_btn.clicked.connect(self._bail_out)
        f_lay.addWidget(bail_btn, 1)

        root.addWidget(footer)

    def _goals_summary_widget(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)

        hdr = QLabel("YOUR UNFINISHED GOALS FOR TODAY")
        hdr.setObjectName("SectionTitle")
        hdr.setStyleSheet("background: transparent;")
        lay.addWidget(hdr)

        snap = self.controller.store.snapshot(is_blocked=True)
        unfinished = [g for g in snap.goals if not g.done]
        if not unfinished:
            lbl = QLabel("No unfinished goals listed (add some in the tray popover so they can judge you).")
            lbl.setObjectName("Muted")
            lbl.setWordWrap(True)
            lbl.setStyleSheet("background: transparent;")
            lay.addWidget(lbl)
        else:
            for g in unfinished[:5]:
                lbl = QLabel(f"☐  {g.text}")
                lbl.setWordWrap(True)
                lbl.setStyleSheet("font-size: 13.5px; background: transparent;")
                lay.addWidget(lbl)
        return card

    def _build_stage1(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 20, 24, 16)
        lay.setSpacing(12)

        snap = self.controller.store.snapshot(is_blocked=True)
        elapsed = format_short_duration(self.controller.store.current_session_duration())
        meta = QLabel(f"You lasted {elapsed}. Peeks caught today: {snap.stats.peeks_blocked}.")
        meta.setObjectName("Muted")
        lay.addWidget(meta)

        roast_box = QFrame()
        roast_box.setObjectName("RoastBanner")
        rb_lay = QVBoxLayout(roast_box)
        rb_lay.setContentsMargins(14, 10, 14, 10)
        roast_lbl = QLabel(roasts.pick(roasts.STAGE1_ROASTS))
        roast_lbl.setWordWrap(True)
        roast_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #fecaca; background: transparent;")
        rb_lay.addWidget(roast_lbl)
        lay.addWidget(roast_box)

        lay.addWidget(self._goals_summary_widget())

        excuse_hdr = QLabel("PICK YOUR PATHETIC EXCUSE:")
        excuse_hdr.setObjectName("SectionTitle")
        lay.addWidget(excuse_hdr)

        self.excuse_group = QButtonGroup(self)
        for idx, exc in enumerate(roasts.EXCUSES):
            rb = QRadioButton(exc)
            rb.toggled.connect(lambda checked, i=idx: self._on_excuse_selected(i) if checked else None)
            self.excuse_group.addButton(rb, idx)
            lay.addWidget(rb)

        lay.addStretch()

        self.stage1_next_btn = QPushButton(f"Wait {self.stage1_remaining}s & Pick an Excuse")
        self.stage1_next_btn.setObjectName("RedPrimary")
        self.stage1_next_btn.setEnabled(False)
        self.stage1_next_btn.setCursor(Qt.PointingHandCursor)
        self.stage1_next_btn.clicked.connect(lambda: self._go_stage(2))
        lay.addWidget(self.stage1_next_btn)
        return page

    def _on_excuse_selected(self, idx: int) -> None:
        self.selected_excuse = idx
        self._update_stage1_button()

    def _update_stage1_button(self) -> None:
        if self.stage1_remaining > 0:
            self.stage1_next_btn.setEnabled(False)
            self.stage1_next_btn.setText(f"Sit with your shame ({self.stage1_remaining}s remaining)...")
        elif self.selected_excuse is None:
            self.stage1_next_btn.setEnabled(False)
            self.stage1_next_btn.setText("Pick one of the pathetic excuses above")
        else:
            self.stage1_next_btn.setEnabled(True)
            self.stage1_next_btn.setText("Continue to Stage 2: Type Your Confession →")

    def _build_stage2(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 20, 24, 16)
        lay.setSpacing(12)

        intro = QLabel("Type the following confession character-for-character. Copy-paste and drag-and-drop are disabled.")
        intro.setObjectName("Muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        target_card = QFrame()
        target_card.setObjectName("Card")
        tc_lay = QVBoxLayout(target_card)
        tc_lay.setContentsMargins(14, 14, 14, 14)
        self.confession_preview = QLabel()
        self.confession_preview.setWordWrap(True)
        self.confession_preview.setTextFormat(Qt.RichText)
        self.confession_preview.setTextInteractionFlags(Qt.NoTextInteraction)
        self.confession_preview.setStyleSheet(
            "font-family: Consolas, 'Cascadia Mono', monospace; font-size: 14px; line-height: 1.5; background: transparent;"
        )
        tc_lay.addWidget(self.confession_preview)
        lay.addWidget(target_card)

        self.paste_warn_lbl = QLabel("")
        self.paste_warn_lbl.setWordWrap(True)
        self.paste_warn_lbl.setStyleSheet("color: #f59e0b; font-weight: 600; font-size: 12.5px;")
        self.paste_warn_lbl.setVisible(False)
        lay.addWidget(self.paste_warn_lbl)

        self.confession_input = NoPasteTextEdit()
        self.confession_input.setPlaceholderText("Start typing your confession here...")
        self.confession_input.setFixedHeight(130)
        self.confession_input.setFont(QFont("Consolas", 11))
        self.confession_input.textChanged.connect(self._on_confession_changed)
        self.confession_input.pasteAttempted.connect(self._on_paste_attempt)
        lay.addWidget(self.confession_input)

        self.confession_count_lbl = QLabel(f"0 / {len(self.target_confession)} characters")
        self.confession_count_lbl.setObjectName("Muted")
        lay.addWidget(self.confession_count_lbl)

        lay.addStretch()

        self.stage2_next_btn = QPushButton("Type the exact confession above to continue")
        self.stage2_next_btn.setObjectName("RedPrimary")
        self.stage2_next_btn.setEnabled(False)
        self.stage2_next_btn.setCursor(Qt.PointingHandCursor)
        self.stage2_next_btn.clicked.connect(lambda: self._go_stage(3))
        lay.addWidget(self.stage2_next_btn)

        self._render_confession_diff("")
        return page

    def _on_paste_attempt(self) -> None:
        self.paste_attempts += 1
        msg = roasts.pick(roasts.PASTE_ROASTS)
        self.paste_warn_lbl.setText(f"⚠ {msg} (Paste attempts: {self.paste_attempts})")
        self.paste_warn_lbl.setVisible(True)

    def _on_confession_changed(self) -> None:
        typed = self.confession_input.toPlainText()
        self._render_confession_diff(typed)
        self.confession_count_lbl.setText(f"{len(typed)} / {len(self.target_confession)} characters")
        exact = typed == self.target_confession
        self.stage2_next_btn.setEnabled(exact)
        self.stage2_next_btn.setText(
            "Continue to Stage 3: Chase Your Dignity →" if exact else "Type the exact confession above to continue"
        )

    def _render_confession_diff(self, typed: str) -> None:
        parts = []
        for idx, ch in enumerate(self.target_confession):
            esc = html.escape(ch)
            if idx < len(typed):
                if typed[idx] == ch:
                    parts.append(f'<span style="color:#22c55e;">{esc}</span>')
                else:
                    parts.append(f'<span style="color:#ffffff; background-color:#dc2626;">{esc}</span>')
            else:
                parts.append(f'<span style="color:#d4d4dc;">{esc}</span>')
        self.confession_preview.setText("".join(parts))

    def _build_stage3(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 20, 24, 16)
        lay.setSpacing(14)

        self.dodge_status_lbl = QLabel(roasts.DODGE_TAUNTS[0])
        self.dodge_status_lbl.setWordWrap(True)
        self.dodge_status_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #fecaca;")
        lay.addWidget(self.dodge_status_lbl)

        self.arena = DodgeArena()
        self.arena.statusChanged.connect(self.dodge_status_lbl.setText)
        self.arena.completed.connect(self._on_dodge_completed)
        lay.addWidget(self.arena, 0, Qt.AlignHCenter)

        lay.addStretch()

        self.stage3_next_btn = QPushButton("Catch the button 5 times first")
        self.stage3_next_btn.setObjectName("RedPrimary")
        self.stage3_next_btn.setEnabled(False)
        self.stage3_next_btn.setCursor(Qt.PointingHandCursor)
        self.stage3_next_btn.clicked.connect(lambda: self._go_stage(4))
        lay.addWidget(self.stage3_next_btn)
        return page

    def _on_dodge_completed(self) -> None:
        self.dodge_done = True
        self.stage3_next_btn.setEnabled(True)
        self.stage3_next_btn.setText("Continue to Stage 4: Prefrontal Cortex Check →")

    def _build_stage4(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 20, 24, 16)
        lay.setSpacing(14)

        intro = QLabel("Solve 3 two-step mental arithmetic problems in a row. Wrong answers roast you and generate a fresh problem.")
        intro.setObjectName("Muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.math_progress_lbl = QLabel("Solved: 0 / 3")
        self.math_progress_lbl.setStyleSheet("color: #22c55e; font-weight: 700; font-size: 13px;")
        lay.addWidget(self.math_progress_lbl)

        math_card = QFrame()
        math_card.setObjectName("Card")
        mc_lay = QVBoxLayout(math_card)
        mc_lay.setContentsMargins(20, 26, 20, 26)
        self.math_prompt_lbl = QLabel(self.current_math.prompt)
        self.math_prompt_lbl.setAlignment(Qt.AlignCenter)
        self.math_prompt_lbl.setStyleSheet("font-size: 32px; font-weight: 800; background: transparent;")
        mc_lay.addWidget(self.math_prompt_lbl)
        lay.addWidget(math_card)

        input_row = QHBoxLayout()
        self.math_input = QLineEdit()
        self.math_input.setPlaceholderText("Enter integer answer...")
        self.math_input.setStyleSheet("font-size: 16px; padding: 10px;")
        self.math_input.returnPressed.connect(self._check_math)
        input_row.addWidget(self.math_input, 1)

        submit_btn = QPushButton("Check")
        submit_btn.setObjectName("RedPrimary")
        submit_btn.setCursor(Qt.PointingHandCursor)
        submit_btn.clicked.connect(self._check_math)
        input_row.addWidget(submit_btn)
        lay.addLayout(input_row)

        self.math_feedback_lbl = QLabel("")
        self.math_feedback_lbl.setWordWrap(True)
        self.math_feedback_lbl.setStyleSheet("font-size: 13px; font-weight: 600;")
        lay.addWidget(self.math_feedback_lbl)

        lay.addStretch()
        return page

    def _check_math(self) -> None:
        raw = self.math_input.text().strip()
        if self.current_math.is_correct(raw):
            self.math_solved += 1
            self.math_progress_lbl.setText(f"Solved: {self.math_solved} / 3")
            self.math_input.clear()
            if self.math_solved >= 3:
                self._go_stage(5)
                return
            self.current_math = MathChallenge.generate()
            self.math_prompt_lbl.setText(self.current_math.prompt)
            self.math_feedback_lbl.setStyleSheet("color: #22c55e; font-size: 13px; font-weight: 600;")
            self.math_feedback_lbl.setText("Correct. Next problem.")
        else:
            QApplication.beep()
            self.current_math = MathChallenge.generate()
            self.math_prompt_lbl.setText(self.current_math.prompt)
            self.math_input.clear()
            self.math_feedback_lbl.setStyleSheet("color: #f87171; font-size: 13px; font-weight: 600;")
            self.math_feedback_lbl.setText(roasts.pick(roasts.MATH_WRONG_ROASTS))

    def _build_stage5(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 16)
        lay.setSpacing(12)

        self.hold_ticker_lbl = QLabel(roasts.hold_ticker_text(0.0))
        self.hold_ticker_lbl.setWordWrap(True)
        self.hold_ticker_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #fecaca;")
        lay.addWidget(self.hold_ticker_lbl)

        lay.addWidget(self._goals_summary_widget())

        self.hold_bar = QProgressBar()
        self.hold_bar.setRange(0, 1500)
        self.hold_bar.setValue(0)
        self.hold_bar.setFormat("0.0s / 15.0s")
        lay.addWidget(self.hold_bar)

        self.early_release_lbl = QLabel("")
        self.early_release_lbl.setWordWrap(True)
        self.early_release_lbl.setStyleSheet("color: #f59e0b; font-size: 12.5px; font-weight: 600;")
        lay.addWidget(self.early_release_lbl)

        self.hold_btn = HoldButton("PRESS AND HOLD FOR 15 SECONDS OF SHAME")
        self.hold_btn.setObjectName("RedPrimary")
        self.hold_btn.setMinimumHeight(54)
        self.hold_btn.setCursor(Qt.PointingHandCursor)
        self.hold_btn.holdStarted.connect(self._start_hold)
        self.hold_btn.holdReleased.connect(self._release_hold)
        lay.addWidget(self.hold_btn)

        self.unlock_box = QFrame()
        self.unlock_box.setVisible(False)
        ub_lay = QHBoxLayout(self.unlock_box)
        ub_lay.setContentsMargins(0, 4, 0, 0)
        ub_lay.setSpacing(10)

        pass_btn = QPushButton("15-Minute Pass (Auto-Relocks)")
        pass_btn.setObjectName("RedOutline")
        pass_btn.setCursor(Qt.PointingHandCursor)
        pass_btn.clicked.connect(lambda: self._finish_unblock(relock_after=15 * 60))
        ub_lay.addWidget(pass_btn, 1)

        full_btn = QPushButton("Full Unblock")
        full_btn.setObjectName("RedPrimary")
        full_btn.setCursor(Qt.PointingHandCursor)
        full_btn.clicked.connect(lambda: self._finish_unblock(relock_after=None))
        ub_lay.addWidget(full_btn, 1)
        lay.addWidget(self.unlock_box)

        self.unblock_err_lbl = QLabel("")
        self.unblock_err_lbl.setWordWrap(True)
        self.unblock_err_lbl.setStyleSheet("color: #f87171; font-size: 12.5px;")
        lay.addWidget(self.unblock_err_lbl)

        lay.addStretch()
        return page

    def _start_hold(self) -> None:
        if not self.hold_completed:
            self.is_holding = True
            self.early_release_lbl.setText("")

    def _release_hold(self) -> None:
        self.is_holding = False

    def _go_stage(self, n: int) -> None:
        self.stage = n
        titles = {
            1: "Confront Your Goals",
            2: "Type Your Confession",
            3: "Chase Your Dignity",
            4: "Wake Up Your Prefrontal Cortex",
            5: "The 15-Second Hold of Shame",
        }
        self.stage_badge.setText(f"STAGE {n} OF 5")
        self.stage_title.setText(titles.get(n, ""))
        self.stack.setCurrentIndex(n - 1)
        if n == 2:
            self.confession_input.setFocus()
        elif n == 4:
            self.math_input.setFocus()

    def _on_second_tick(self) -> None:
        if self.stage == 1 and self.is_active_window and self.stage1_remaining > 0:
            self.stage1_remaining -= 1
            self._update_stage1_button()

    def _on_hold_tick(self) -> None:
        if self.stage != 5 or self.hold_completed:
            return
        if self.is_holding and self.is_active_window:
            self.hold_elapsed = min(self.hold_target, self.hold_elapsed + 0.05)
            self.hold_bar.setValue(int(self.hold_elapsed * 100))
            self.hold_bar.setFormat(f"{self.hold_elapsed:.1f}s / {self.hold_target:.1f}s")
            self.hold_ticker_lbl.setText(roasts.hold_ticker_text(self.hold_elapsed))
            if self.hold_elapsed >= self.hold_target:
                self.hold_completed = True
                self.is_holding = False
                self.hold_btn.setEnabled(False)
                self.hold_btn.setText("Hold Complete — Choose Your Fate Below")
                self.early_release_lbl.setText("")
                self.unlock_box.setVisible(True)
        elif self.hold_elapsed > 0:
            formatted = f"{self.hold_elapsed:.1f}"
            if self.is_active_window:
                self.early_release_lbl.setText(f"Let go at {formatted}s! Almost showed self-control. Back to zero.")
            else:
                self.early_release_lbl.setText(f"Switched windows at {formatted}s! Eyes on the shame button. Back to zero.")
            self.hold_elapsed = 0.0
            self.is_holding = False
            self.hold_bar.setValue(0)
            self.hold_bar.setFormat("0.0s / 15.0s")
            self.hold_ticker_lbl.setText(roasts.hold_ticker_text(0.0))

    def _finish_unblock(self, relock_after):
        ok, err = self.controller.complete_unblock(relock_after=relock_after)
        if ok:
            self.completed_unblock = True
            self.close()
        else:
            self.unblock_err_lbl.setText(err or "Failed to unblock.")

    def _bail_out(self) -> None:
        self.close()

    def changeEvent(self, event):
        if event.type() == QEvent.ActivationChange:
            self.is_active_window = self.isActiveWindow()
            if not self.is_active_window:
                self.is_holding = False
                if self.stage in (1, 5):
                    self.window_pause_lbl.setText("PAUSED — Focus this window!")
            else:
                self.window_pause_lbl.setText("")
        super().changeEvent(event)

    def closeEvent(self, event):
        self.second_timer.stop()
        self.hold_timer.stop()
        if not self.completed_unblock:
            self.controller.record_gauntlet_abandoned()
        self.controller.on_gauntlet_closed()
        super().closeEvent(event)
