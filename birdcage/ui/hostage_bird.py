from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class _PixelBirdCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(48, 48)
        self.mode = "idle"  # idle, lv1, lv2, lv3, lv4, panic, resigned, clown

    def set_mode(self, mode: str) -> None:
        if self.mode != mode:
            self.mode = mode
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, False)
        px = 3  # 16x16 pixel grid -> 48x48

        def dot(x, y, col, w=1, h=1):
            p.fillRect(QRectF(x * px, y * px, w * px, h * px), QColor(col))

        # Background badge
        p.fillRect(self.rect(), QColor("#15151d"))

        if self.mode == "resigned":
            # Tiny resignation paper + bindle stick
            dot(3, 2, "#f4f4f6", 9, 12)
            dot(5, 4, "#64748b", 5, 1)
            dot(5, 6, "#64748b", 5, 1)
            dot(5, 8, "#64748b", 4, 1)
            dot(5, 11, "#ef4444", 3, 1)
            # Little packed bindle on right
            dot(12, 9, "#a16207", 3, 1)
            dot(13, 10, "#dc2626", 2, 2)
            p.end()
            return

        body_col = "#f8fafc" if self.mode == "clown" else ("#22c55e" if self.mode.startswith("lv") else "#f59e0b")
        belly_col = "#e2e8f0" if self.mode == "clown" else ("#86efac" if self.mode.startswith("lv") else "#fde68a")

        # Body & head
        dot(4, 7, body_col, 7, 5)
        dot(5, 4, body_col, 6, 4)
        dot(5, 9, belly_col, 4, 2)
        # Tail
        dot(2, 8, body_col, 2, 2)
        # Feet
        dot(6, 12, "#f59e0b", 1, 2)
        dot(9, 12, "#f59e0b", 1, 2)
        # Beak
        dot(11, 6, "#fb923c", 2, 2)
        # Eye
        dot(9, 5, "#0f172a", 1, 1)

        if self.mode == "panic":
            # Wide panicked eye + sweat drops
            dot(8, 5, "#ffffff", 2, 2)
            dot(9, 5, "#0f172a", 1, 1)
            dot(3, 3, "#38bdf8", 1, 2)
            dot(13, 3, "#38bdf8", 1, 2)
            # Open panicked beak
            dot(11, 5, "#ef4444", 2, 1)
            dot(11, 7, "#ef4444", 2, 1)
        elif self.mode == "clown":
            # Rainbow wig + red nose
            dot(4, 2, "#ef4444", 2, 2)
            dot(6, 1, "#f59e0b", 2, 2)
            dot(8, 1, "#22c55e", 2, 2)
            dot(10, 2, "#3b82f6", 2, 2)
            dot(11, 6, "#ef4444", 2, 2)
        elif self.mode == "lv2":
            # Tiny coffee cup
            dot(12, 10, "#ffffff", 3, 3)
            dot(13, 10, "#78350f", 1, 1)
            dot(13, 8, "#94a3b8", 1, 1)
        elif self.mode == "lv3":
            # Cool sunglasses
            dot(7, 5, "#09090b", 4, 2)
            dot(8, 5, "#38bdf8", 1, 1)
            dot(10, 5, "#38bdf8", 1, 1)
        elif self.mode == "lv4":
            # Golden crown + sunglasses
            dot(5, 2, "#facc15", 6, 2)
            dot(5, 1, "#facc15", 1, 1)
            dot(7, 1, "#facc15", 2, 1)
            dot(10, 1, "#facc15", 1, 1)
            dot(7, 5, "#09090b", 4, 1)

        p.end()


class HostageBirdWidget(QFrame):
    """Displays the pixel-art Hostage Bird that levels up on focus streaks, panics during gauntlet, and resigns on unblock."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(10)

        self.canvas = _PixelBirdCanvas()
        lay.addWidget(self.canvas)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        self.title_lbl = QLabel("")
        self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; background: transparent;")
        self.msg_lbl = QLabel("")
        self.msg_lbl.setObjectName("Muted")
        self.msg_lbl.setWordWrap(True)
        self.msg_lbl.setStyleSheet("font-size: 11px; background: transparent;")
        text_col.addWidget(self.title_lbl)
        text_col.addWidget(self.msg_lbl)
        lay.addLayout(text_col, 1)

    def update_status(
        self,
        is_blocked: bool,
        session_seconds: float,
        gauntlet_open: bool,
        bird_resigned: bool,
        clown_mode: bool,
    ) -> None:
        if gauntlet_open:
            self.canvas.set_mode("panic")
            self.title_lbl.setText("HOSTAGE BIRD — PANICKING")
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #f87171; background: transparent;")
            self.msg_lbl.setText("PLEASE DON'T OPEN IT. WE WERE DOING SO WELL.")
            return

        if bird_resigned and not is_blocked:
            self.canvas.set_mode("resigned")
            self.title_lbl.setText("RESIGNATION LETTER")
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #fca5a5; background: transparent;")
            self.msg_lbl.setText("I cannot work in these conditions. Enjoy your 45-minute scroll. — Your Bird")
            return

        if clown_mode:
            self.canvas.set_mode("clown")
            self.title_lbl.setText("CLOWN BIRD (3+ UNBLOCKS TODAY)")
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #f59e0b; background: transparent;")
            self.msg_lbl.setText("Honk honk. You earned this icon for the rest of the day.")
            return

        if not is_blocked:
            self.canvas.set_mode("idle")
            self.title_lbl.setText("Hostage Bird · On Standby")
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #f4f4f6; background: transparent;")
            self.msg_lbl.setText("Lock the cage to start leveling up your streak.")
            return

        mins = session_seconds / 60.0
        if mins >= 120:
            self.canvas.set_mode("lv4")
            self.title_lbl.setText("Lv.4 King Bird (2h+ streak)")
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #facc15; background: transparent;")
            self.msg_lbl.setText("Untouchable. Prefrontal cortex operating at peak wattage.")
        elif mins >= 45:
            self.canvas.set_mode("lv3")
            self.title_lbl.setText("Lv.3 Cool Bird (45m+ streak)")
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #38bdf8; background: transparent;")
            self.msg_lbl.setText("Got sunglasses. Next unlock: golden crown at 2h.")
        elif mins >= 15:
            self.canvas.set_mode("lv2")
            self.title_lbl.setText("Lv.2 Caffeinated Bird (15m+ streak)")
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #4ade80; background: transparent;")
            self.msg_lbl.setText("Locked in with coffee. Next unlock: shades at 45m.")
        else:
            self.canvas.set_mode("lv1")
            self.title_lbl.setText("Lv.1 Baby Bird (Caged)")
            self.title_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #86efac; background: transparent;")
            self.msg_lbl.setText("Stay caged 15m to earn coffee. Don't betray me.")
