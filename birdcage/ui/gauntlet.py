import html
import math
import random
import time

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QTextEdit,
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

    def __init__(self, target_clicks: int = 5, repeat_offender: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setFixedSize(560, 220)
        self.setMouseTracking(True)

        self.clicks = 0
        self.target_clicks = target_clicks
        self.repeat_offender = repeat_offender
        self.dodges_per_target = 3 if repeat_offender else 2
        self.dodges_left = self.dodges_per_target
        self.trigger_radius = 92 if repeat_offender else 76
        self._last_dodge_ts = 0.0

        self.btn = QPushButton(roasts.DODGE_BUTTON_LABELS[0], self)
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setStyleSheet(
            "QPushButton {"
            "  background-color: #dc2626;"
            "  border: 1px solid #ef4444;"
            "  border-radius: 8px;"
            "  color: #ffffff;"
            "  font-weight: 700;"
            f"  font-size: {'11.5px' if repeat_offender else '12.5px'};"
            "  padding: 4px 10px;"
            "}"
            "QPushButton:hover { background-color: #b91c1c; }"
            "QPushButton:disabled {"
            "  background-color: #166534;"
            "  border-color: #22c55e;"
            "  color: #dcfce7;"
            "}"
        )
        self.btn.setFixedHeight(32 if repeat_offender else 36)
        self._fit_button_width()
        self.btn.clicked.connect(self._on_clicked)
        self.btn.setMouseTracking(True)
        self.btn.installEventFilter(self)
        self._place_random(initial=True)

    def _fit_button_width(self) -> None:
        fm = self.btn.fontMetrics()
        min_w = 122 if self.repeat_offender else 138
        text_w = fm.horizontalAdvance(self.btn.text()) + 28
        self.btn.setFixedWidth(max(min_w, text_w))

    def _place_random(self, initial: bool = False, cursor_pos: QPoint = None) -> None:
        pad = 14
        max_x = max(pad, self.width() - self.btn.width() - pad)
        max_y = max(pad, self.height() - self.btn.height() - pad)
        if initial:
            self.btn.move((max_x + pad) // 2, (max_y + pad) // 2)
            return

        cur = self.btn.pos()
        best_pt = None
        best_score = -1.0
        for _ in range(24):
            nx = random.randint(pad, max_x)
            ny = random.randint(pad, max_y)
            cx = nx + self.btn.width() / 2.0
            cy = ny + self.btn.height() / 2.0
            dist_prev = math.hypot(nx - cur.x(), ny - cur.y())
            dist_cursor = (
                math.hypot(cx - cursor_pos.x(), cy - cursor_pos.y())
                if cursor_pos is not None
                else 999.0
            )
            if dist_prev > 120 and dist_cursor > self.trigger_radius + 55:
                self.btn.move(nx, ny)
                return
            score = min(dist_prev, dist_cursor)
            if score > best_score:
                best_score = score
                best_pt = (nx, ny)

        if best_pt is not None:
            self.btn.move(best_pt[0], best_pt[1])
        else:
            self.btn.move(random.randint(pad, max_x), random.randint(pad, max_y))

    def _try_dodge(self, cursor_pos: QPoint) -> bool:
        if self.clicks >= self.target_clicks or self.dodges_left <= 0:
            return False
        now = time.monotonic()
        if now - self._last_dodge_ts < 0.18:
            return False
        self._last_dodge_ts = now
        self.dodges_left -= 1
        self._place_random(cursor_pos=cursor_pos)
        return True

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self.clicks < self.target_clicks and self.dodges_left > 0:
            center = self.btn.geometry().center()
            dist = math.hypot(pos.x() - center.x(), pos.y() - center.y())
            if dist < self.trigger_radius:
                self._try_dodge(pos)
        super().mouseMoveEvent(event)

    def eventFilter(self, obj, event):
        if obj is self.btn and event.type() == QEvent.Enter:
            if self.dodges_left > 0 and self.clicks < self.target_clicks:
                cursor_pos = self.mapFromGlobal(self.cursor().pos())
                if self._try_dodge(cursor_pos):
                    return True
        return super().eventFilter(obj, event)

    def _on_clicked(self) -> None:
        self.clicks += 1
        taunt = roasts.DODGE_TAUNTS[min(self.clicks, len(roasts.DODGE_TAUNTS) - 1)]
        self.statusChanged.emit(f"{self.clicks}/{self.target_clicks} — {taunt}")
        if self.clicks >= self.target_clicks:
            self.btn.setEnabled(False)
            self.btn.setText(f"Caught ({self.target_clicks}/{self.target_clicks})")
            self._fit_button_width()
            self.completed.emit()
        else:
            label_idx = self.clicks % len(roasts.DODGE_BUTTON_LABELS)
            self.btn.setText(roasts.DODGE_BUTTON_LABELS[label_idx])
            self._fit_button_width()
            self.dodges_left = self.dodges_per_target
            cursor_pos = self.mapFromGlobal(self.cursor().pos())
            self._place_random(cursor_pos=cursor_pos)


class RateLimitedTermsEdit(QTextEdit):
    """Scrollable EULA that caps scroll speed so you cannot flick to the bottom."""

    reachedBottom = Signal()
    speedWarning = Signal(str)

    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlainText(text)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.verticalScrollBar().setEnabled(False)  # Prevent dragging the scrollbar thumb directly
        self._last_scroll_ts = 0.0
        self._bottom_hit = False

    def _advance(self, pixels: int) -> None:
        now = time.monotonic()
        if now - self._last_scroll_ts < 0.11:
            self.speedWarning.emit("Slow down, speed-reader. Savor your bad decisions line by line.")
            return
        self._last_scroll_ts = now
        sb = self.verticalScrollBar()
        step = max(-28, min(28, pixels))
        new_val = max(sb.minimum(), min(sb.maximum(), sb.value() + step))
        sb.setValue(new_val)
        if sb.maximum() > 0 and new_val >= sb.maximum() - 4 and not self._bottom_hit:
            self._bottom_hit = True
            self.reachedBottom.emit()

    def wheelEvent(self, event):
        dy = event.angleDelta().y()
        if dy < 0:
            self._advance(26)
        elif dy > 0:
            self._advance(-26)
        event.accept()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_PageDown, Qt.Key_End, Qt.Key_Space):
            self.speedWarning.emit("Nice try skipping ahead. Use your scroll wheel or Down arrow slowly.")
            return
        if event.key() == Qt.Key_Down:
            self._advance(22)
            return
        if event.key() == Qt.Key_Up:
            self._advance(-22)
            return
        super().keyPressEvent(event)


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
    """The 7-Stage Walk of Shame window with escalating repeat-offender penalties."""

    TOTAL_STAGES = 7

    def __init__(self, controller):
        super().__init__(None, Qt.Window)
        self.controller = controller
        self.setWindowTitle("Birdcage — Walk of Shame")
        self.setFixedSize(640, 670)

        self.tier = self.controller.store.escalation_tier()  # 0=normal, 1=2nd unblock, 2=3rd+ (clown)
        self.repeat_offender = self.tier >= 1
        self.clown_tier = self.tier >= 2

        self.stage = 1
        self.is_active_window = True
        self.completed_unblock = False

        # Stage 1: Confront Your Goals
        self.stage1_remaining = 10 if self.tier == 0 else (20 if self.tier == 1 else 25)
        self.selected_excuse = None

        # Stage 2: Shame CAPTCHA
        self.captcha_tiles = list(roasts.CAPTCHA_TILES)
        random.shuffle(self.captcha_tiles)
        self.captcha_fails = 0

        # Stage 3: No-Paste Confession (2x length on repeat unblock)
        self.target_confession = roasts.pick_confession(double_length=self.repeat_offender)
        self.paste_attempts = 0

        # Stage 4: Chase Your Dignity
        self.dodge_target_clicks = 8 if self.repeat_offender else 5
        self.dodge_done = False

        # Stage 5: Prefrontal Cortex Math
        self.math_target = 4 if self.repeat_offender else 3
        self.math_solved = 0
        self.current_math = MathChallenge.generate()

        # Stage 6: Speed-Limited Terms of Surrender
        self.terms_read = False

        # Stage 7: Hold of Shame
        self.hold_target = 25.0 if self.repeat_offender else 15.0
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

        self.stage_badge = QLabel(f"STAGE 1 OF {self.TOTAL_STAGES}")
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

        if self.repeat_offender:
            esc_lbl = QLabel("CLOWN TIER" if self.clown_tier else "REPEAT OFFENDER 2×")
            esc_lbl.setStyleSheet(
                "color: #fde68a; background-color: rgba(245, 158, 11, 0.18); "
                "border: 1px solid rgba(245, 158, 11, 0.45); border-radius: 8px; "
                "padding: 2px 8px; font-size: 10px; font-weight: 800;"
            )
            top_lay.addWidget(esc_lbl)

        self.window_pause_lbl = QLabel("")
        self.window_pause_lbl.setStyleSheet("color: #f59e0b; font-size: 11.5px; font-weight: 600; background: transparent;")
        top_lay.addWidget(self.window_pause_lbl)
        root.addWidget(top)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_stage1())
        self.stack.addWidget(self._build_stage2_captcha())
        self.stack.addWidget(self._build_stage3_confession())
        self.stack.addWidget(self._build_stage4_dodge())
        self.stack.addWidget(self._build_stage5_math())
        self.stack.addWidget(self._build_stage6_terms())
        self.stack.addWidget(self._build_stage7_hold())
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
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(5)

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
                lbl.setStyleSheet("font-size: 13px; background: transparent;")
                lay.addWidget(lbl)
        return card

    # --- STAGE 1: CONFRONT YOUR GOALS ---
    def _build_stage1(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 14)
        lay.setSpacing(10)

        snap = self.controller.store.snapshot(is_blocked=True)
        elapsed = format_short_duration(self.controller.store.current_session_duration())
        meta_text = f"You lasted {elapsed}. Peeks caught today: {snap.stats.peeks_blocked}."
        mins_since = self.controller.store.minutes_since_last_unblock()
        if mins_since is not None:
            meta_text += f" You literally just unblocked {mins_since}m ago."
        meta = QLabel(meta_text)
        meta.setObjectName("Muted")
        meta.setWordWrap(True)
        lay.addWidget(meta)

        roast_box = QFrame()
        roast_box.setObjectName("RoastBanner")
        rb_lay = QVBoxLayout(roast_box)
        rb_lay.setContentsMargins(14, 10, 14, 10)
        roast_lbl = QLabel(roasts.pick(roasts.STAGE1_ROASTS))
        roast_lbl.setWordWrap(True)
        roast_lbl.setStyleSheet("font-size: 13.5px; font-weight: 600; color: #fecaca; background: transparent;")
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

        self.stage1_next_btn = QPushButton(f"Sit with your shame ({self.stage1_remaining}s remaining)...")
        self.stage1_next_btn.setObjectName("RedPrimary")
        self.stage1_next_btn.setEnabled(False)
        self.stage1_next_btn.setCursor(Qt.PointingHandCursor)
        self.stage1_next_btn.clicked.connect(lambda: self._go_stage(2))
        lay.addWidget(self.stage1_next_btn)
        return page

    def _on_excuse_selected(self, idx: int) -> None:
        self.selected_excuse = idx
        self.controller.store.record_excuse(roasts.EXCUSES[idx])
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
            self.stage1_next_btn.setText("Continue to Stage 2: The Shame CAPTCHA →")

    # --- STAGE 2: SHAME CAPTCHA ---
    def _build_stage2_captcha(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 14)
        lay.setSpacing(12)

        hdr_card = QFrame()
        hdr_card.setStyleSheet("background-color: #1d4ed8; border-radius: 10px;")
        hc_lay = QVBoxLayout(hdr_card)
        hc_lay.setContentsMargins(16, 12, 16, 12)
        t1 = QLabel("Select all squares containing a")
        t1.setStyleSheet("color: #dbeafe; font-size: 12px; background: transparent;")
        t2 = QLabel("VALID REASON TO OPEN SOCIAL MEDIA RIGHT NOW")
        t2.setStyleSheet("color: #ffffff; font-size: 15px; font-weight: 800; background: transparent;")
        hc_lay.addWidget(t1)
        hc_lay.addWidget(t2)
        lay.addWidget(hdr_card)

        self.captcha_status_lbl = QLabel("Prove you are a rational human being.")
        self.captcha_status_lbl.setObjectName("Muted")
        self.captcha_status_lbl.setWordWrap(True)
        lay.addWidget(self.captcha_status_lbl)

        grid_wrap = QFrame()
        grid_wrap.setObjectName("Card")
        self.captcha_grid = QGridLayout(grid_wrap)
        self.captcha_grid.setContentsMargins(12, 12, 12, 12)
        self.captcha_grid.setSpacing(8)
        self.captcha_buttons = []
        for idx in range(9):
            btn = QPushButton(self.captcha_tiles[idx])
            btn.setMinimumHeight(74)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._on_captcha_tile_clicked(i))
            self.captcha_buttons.append(btn)
            self.captcha_grid.addWidget(btn, idx // 3, idx % 3)
        lay.addWidget(grid_wrap)

        lay.addStretch()

        # Tiny, low-contrast honest escape link at the bottom
        honest_row = QHBoxLayout()
        honest_row.addStretch()
        honest_btn = QPushButton("None of these — I just have no impulse control")
        honest_btn.setObjectName("SubtleBtn")
        honest_btn.setCursor(Qt.PointingHandCursor)
        honest_btn.setStyleSheet(
            "color: #5b5b69; font-size: 11px; text-decoration: underline; background: transparent; border: none;"
        )
        honest_btn.clicked.connect(lambda: self._go_stage(3))
        honest_row.addWidget(honest_btn)
        honest_row.addStretch()
        lay.addLayout(honest_row)
        return page

    def _on_captcha_tile_clicked(self, idx: int) -> None:
        self.captcha_fails += 1
        QApplication.beep()
        random.shuffle(self.captcha_tiles)
        for i, btn in enumerate(self.captcha_buttons):
            btn.setText(self.captcha_tiles[i])
        roast = roasts.pick(roasts.CAPTCHA_FAIL_ROASTS)
        self.captcha_status_lbl.setStyleSheet("color: #f87171; font-weight: 600;")
        self.captcha_status_lbl.setText(f"✗ {roast} (Failed attempts: {self.captcha_fails})")

    # --- STAGE 3: TYPE YOUR CONFESSION ---
    def _build_stage3_confession(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 14)
        lay.setSpacing(10)

        note = (
            "REPEAT OFFENDER PENALTY: Double-length confession. Type character-for-character (paste disabled)."
            if self.repeat_offender
            else "Type the following confession character-for-character. Copy-paste and drag-and-drop are disabled."
        )
        intro = QLabel(note)
        intro.setObjectName("Muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        target_card = QFrame()
        target_card.setObjectName("Card")
        tc_lay = QVBoxLayout(target_card)
        tc_lay.setContentsMargins(14, 12, 14, 12)
        self.confession_preview = QLabel()
        self.confession_preview.setWordWrap(True)
        self.confession_preview.setTextFormat(Qt.RichText)
        self.confession_preview.setTextInteractionFlags(Qt.NoTextInteraction)
        self.confession_preview.setStyleSheet(
            "font-family: Consolas, 'Cascadia Mono', monospace; font-size: 13px; line-height: 1.45; background: transparent;"
        )
        tc_lay.addWidget(self.confession_preview)
        lay.addWidget(target_card)

        self.paste_warn_lbl = QLabel("")
        self.paste_warn_lbl.setWordWrap(True)
        self.paste_warn_lbl.setStyleSheet("color: #f59e0b; font-weight: 600; font-size: 12px;")
        self.paste_warn_lbl.setVisible(False)
        lay.addWidget(self.paste_warn_lbl)

        self.confession_input = NoPasteTextEdit()
        self.confession_input.setPlaceholderText("Start typing your confession here...")
        self.confession_input.setFixedHeight(125)
        self.confession_input.setFont(QFont("Consolas", 10.5))
        self.confession_input.textChanged.connect(self._on_confession_changed)
        self.confession_input.pasteAttempted.connect(self._on_paste_attempt)
        lay.addWidget(self.confession_input)

        self.confession_count_lbl = QLabel(f"0 / {len(self.target_confession)} characters")
        self.confession_count_lbl.setObjectName("Muted")
        lay.addWidget(self.confession_count_lbl)

        lay.addStretch()

        self.stage3_next_btn = QPushButton("Type the exact confession above to continue")
        self.stage3_next_btn.setObjectName("RedPrimary")
        self.stage3_next_btn.setEnabled(False)
        self.stage3_next_btn.setCursor(Qt.PointingHandCursor)
        self.stage3_next_btn.clicked.connect(lambda: self._go_stage(4))
        lay.addWidget(self.stage3_next_btn)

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
        self.stage3_next_btn.setEnabled(exact)
        self.stage3_next_btn.setText(
            "Continue to Stage 4: Chase Your Dignity →" if exact else "Type the exact confession above to continue"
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

    # --- STAGE 4: CHASE YOUR DIGNITY ---
    def _build_stage4_dodge(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 14)
        lay.setSpacing(14)

        self.dodge_status_lbl = QLabel(
            f"Click the tiny dodging button {self.dodge_target_clicks} times to prove how desperate you are for slop."
        )
        self.dodge_status_lbl.setWordWrap(True)
        self.dodge_status_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #fecaca;")
        lay.addWidget(self.dodge_status_lbl)

        self.arena = DodgeArena(
            target_clicks=self.dodge_target_clicks,
            repeat_offender=self.repeat_offender,
        )
        self.arena.statusChanged.connect(self.dodge_status_lbl.setText)
        self.arena.completed.connect(self._on_dodge_completed)
        lay.addWidget(self.arena, 0, Qt.AlignHCenter)

        lay.addStretch()

        self.stage4_next_btn = QPushButton(f"Catch the button {self.dodge_target_clicks} times first")
        self.stage4_next_btn.setObjectName("RedPrimary")
        self.stage4_next_btn.setEnabled(False)
        self.stage4_next_btn.setCursor(Qt.PointingHandCursor)
        self.stage4_next_btn.clicked.connect(lambda: self._go_stage(5))
        lay.addWidget(self.stage4_next_btn)
        return page

    def _on_dodge_completed(self) -> None:
        self.dodge_done = True
        self.stage4_next_btn.setEnabled(True)
        self.stage4_next_btn.setText("Continue to Stage 5: Prefrontal Cortex Check →")

    # --- STAGE 5: PREFRONTAL CORTEX MATH ---
    def _build_stage5_math(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 14)
        lay.setSpacing(14)

        intro = QLabel(
            f"Solve {self.math_target} two-step mental arithmetic problems in a row. "
            "Wrong answers roast you and generate a fresh problem."
        )
        intro.setObjectName("Muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.math_progress_lbl = QLabel(f"Solved: 0 / {self.math_target}")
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

    def _shake_window(self) -> None:
        orig = self.pos()
        offsets = [(-12, 0), (12, 0), (-10, 0), (10, 0), (-6, 0), (6, 0), (0, 0)]
        for i, (dx, dy) in enumerate(offsets):
            QTimer.singleShot(i * 35, lambda ox=orig.x() + dx, oy=orig.y() + dy: self.move(ox, oy))

    def _check_math(self) -> None:
        raw = self.math_input.text().strip()
        if self.current_math.is_correct(raw):
            self.math_solved += 1
            self.math_progress_lbl.setText(f"Solved: {self.math_solved} / {self.math_target}")
            self.math_input.clear()
            if self.math_solved >= self.math_target:
                self._go_stage(6)
                return
            self.current_math = MathChallenge.generate()
            self.math_prompt_lbl.setText(self.current_math.prompt)
            self.math_feedback_lbl.setStyleSheet("color: #22c55e; font-size: 13px; font-weight: 600;")
            self.math_feedback_lbl.setText("Correct. Next problem.")
        else:
            QApplication.beep()
            if self.clown_tier:
                self._shake_window()
            self.current_math = MathChallenge.generate()
            self.math_prompt_lbl.setText(self.current_math.prompt)
            self.math_input.clear()
            self.math_feedback_lbl.setStyleSheet("color: #f87171; font-size: 13px; font-weight: 600;")
            self.math_feedback_lbl.setText(roasts.pick(roasts.MATH_WRONG_ROASTS))

    # --- STAGE 6: SPEED-LIMITED TERMS OF SURRENDER ---
    def _build_stage6_terms(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 14)
        lay.setSpacing(10)

        intro = QLabel(
            "Scroll slowly to the bottom of the Terms of Surrender. "
            "Scrollbar dragging and speed-scrolling are disabled."
        )
        intro.setObjectName("Muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self.terms_warn_lbl = QLabel("")
        self.terms_warn_lbl.setStyleSheet("color: #f59e0b; font-size: 12px; font-weight: 600;")
        lay.addWidget(self.terms_warn_lbl)

        self.terms_box = RateLimitedTermsEdit(roasts.TERMS_OF_SURRENDER)
        self.terms_box.setFont(QFont("Consolas", 10))
        self.terms_box.setMinimumHeight(310)
        self.terms_box.speedWarning.connect(self.terms_warn_lbl.setText)
        self.terms_box.reachedBottom.connect(self._on_terms_bottom)
        lay.addWidget(self.terms_box, 1)

        self.stage6_next_btn = QPushButton("Scroll slowly to the very bottom to accept")
        self.stage6_next_btn.setObjectName("RedPrimary")
        self.stage6_next_btn.setEnabled(False)
        self.stage6_next_btn.setCursor(Qt.PointingHandCursor)
        self.stage6_next_btn.clicked.connect(lambda: self._go_stage(7))
        lay.addWidget(self.stage6_next_btn)
        return page

    def _on_terms_bottom(self) -> None:
        self.terms_read = True
        self.terms_warn_lbl.setStyleSheet("color: #22c55e; font-size: 12px; font-weight: 600;")
        self.terms_warn_lbl.setText("You actually scrolled through the whole thing. Impressive.")
        self.stage6_next_btn.setEnabled(True)
        self.stage6_next_btn.setText("I Accept the Terms of Surrender → Final Stage")

    # --- STAGE 7: HOLD OF SHAME ---
    def _build_stage7_hold(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 18, 24, 14)
        lay.setSpacing(12)

        self.hold_ticker_lbl = QLabel(
            f"Hold the button for {int(self.hold_target)} unbroken seconds while staring at your unfinished goals."
        )
        self.hold_ticker_lbl.setWordWrap(True)
        self.hold_ticker_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #fecaca;")
        lay.addWidget(self.hold_ticker_lbl)

        lay.addWidget(self._goals_summary_widget())

        self.hold_bar = QProgressBar()
        self.hold_bar.setRange(0, int(self.hold_target * 100))
        self.hold_bar.setValue(0)
        self.hold_bar.setFormat(f"0.0s / {self.hold_target:.1f}s")
        lay.addWidget(self.hold_bar)

        self.early_release_lbl = QLabel("")
        self.early_release_lbl.setWordWrap(True)
        self.early_release_lbl.setStyleSheet("color: #f59e0b; font-size: 12.5px; font-weight: 600;")
        lay.addWidget(self.early_release_lbl)

        self.hold_btn = HoldButton(f"PRESS AND HOLD FOR {int(self.hold_target)} SECONDS OF SHAME")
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
            2: "The Shame CAPTCHA",
            3: "Type Your Confession",
            4: "Chase Your Dignity",
            5: "Wake Up Your Prefrontal Cortex",
            6: "Terms of Surrender",
            7: f"The {int(self.hold_target)}-Second Hold of Shame",
        }
        self.stage_badge.setText(f"STAGE {n} OF {self.TOTAL_STAGES}")
        self.stage_title.setText(titles.get(n, ""))
        self.stack.setCurrentIndex(n - 1)
        if n == 3:
            self.confession_input.setFocus()
        elif n == 5:
            self.math_input.setFocus()
        elif n == 6:
            self.terms_box.setFocus()

    def _on_second_tick(self) -> None:
        if self.stage == 1 and self.is_active_window and self.stage1_remaining > 0:
            self.stage1_remaining -= 1
            self._update_stage1_button()

    def _on_hold_tick(self) -> None:
        if self.stage != 7 or self.hold_completed:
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
            self.hold_bar.setFormat(f"0.0s / {self.hold_target:.1f}s")
            self.hold_ticker_lbl.setText(roasts.hold_ticker_text(0.0))

    def _finish_unblock(self, relock_after):
        excuse = roasts.EXCUSES[self.selected_excuse] if self.selected_excuse is not None else None
        ok, err = self.controller.complete_unblock(relock_after=relock_after, excuse=excuse)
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
                if self.stage in (1, 7):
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
