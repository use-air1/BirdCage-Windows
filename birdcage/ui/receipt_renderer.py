from pathlib import Path
from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QApplication

from ..core.receipt import ShameReceiptData
from ..core.url_matcher import ALL_SITES


def render_shame_receipt_image(data: ShameReceiptData) -> QImage:
    width = 460
    height = 610
    img = QImage(width, height, QImage.Format_ARGB32)
    img.fill(QColor("#0e0e13"))

    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)

    # Outer receipt card
    p.setPen(QPen(QColor("#2c2c38"), 2))
    p.setBrush(QColor("#15151d"))
    p.drawRoundedRect(QRectF(16, 16, width - 32, height - 32), 14, 14)

    mono_bold = QFont("Consolas", 13, QFont.Bold)
    mono_hdr = QFont("Consolas", 16, QFont.Bold)
    mono_reg = QFont("Consolas", 11)
    mono_sm = QFont("Consolas", 10)

    y = 48
    p.setFont(mono_hdr)
    p.setPen(QColor("#f4f4f6"))
    p.drawText(QRectF(32, y, width - 64, 26), Qt.AlignCenter, "BIRDCAGE SHAME RECEIPT")
    y += 26

    p.setFont(mono_sm)
    p.setPen(QColor("#9a9aa6"))
    p.drawText(QRectF(32, y, width - 64, 18), Qt.AlignCenter, f"WINDOWS EDITION  ·  {data.date_str}")
    y += 28

    def divider(ypos: int):
        p.setPen(QPen(QColor("#2e2e3d"), 1, Qt.DashLine))
        p.drawLine(36, ypos, width - 36, ypos)

    def kv(ypos: int, label: str, value: str, val_color: str = "#f4f4f6"):
        p.setFont(mono_reg)
        p.setPen(QColor("#9a9aa6"))
        p.drawText(QRectF(38, ypos, 220, 22), Qt.AlignLeft | Qt.AlignVCenter, label)
        p.setPen(QColor(val_color))
        p.drawText(QRectF(230, ypos, width - 268, 22), Qt.AlignRight | Qt.AlignVCenter, value)

    divider(y)
    y += 14

    kv(y, "FOCUSED TODAY", data.focus_time, "#4ade80")
    y += 26
    kv(y, "GOALS COMPLETED", f"{data.goals_done} / {data.goals_total}")
    y += 26
    kv(y, "URGES DEFEATED", str(data.urges_defeated), "#4ade80")
    y += 26
    kv(y, "UNBLOCKS COMPLETED", str(data.unblocks_completed), "#f87171" if data.unblocks_completed else "#f4f4f6")
    y += 26
    kv(y, "TOTAL PEEKS CAUGHT", str(data.peeks_total), "#f59e0b" if data.peeks_total else "#f4f4f6")
    y += 30

    divider(y)
    y += 12

    p.setFont(mono_sm)
    p.setPen(QColor("#7e7e8f"))
    p.drawText(QRectF(38, y, width - 76, 18), Qt.AlignLeft, "PEEKS BY PLATFORM")
    y += 22

    for site in ALL_SITES:
        cnt = data.peeks_by_site.get(site, 0)
        kv(y, f"  {site}", str(cnt), "#fca5a5" if cnt > 0 else "#7e7e8f")
        y += 22

    y += 8
    divider(y)
    y += 14

    gf = data.goldfish_record if data.goldfish_record is not None else "N/A"
    kv(y, "GOLDFISH RECORD", gf, "#fbbf24" if data.goldfish_record else "#9a9aa6")
    y += 28

    p.setFont(mono_sm)
    p.setPen(QColor("#7e7e8f"))
    p.drawText(QRectF(38, y, width - 76, 16), Qt.AlignLeft, "LAST RECORDED EXCUSE:")
    y += 18

    p.setFont(mono_sm)
    p.setPen(QColor("#e4e4ec"))
    p.drawText(QRectF(38, y, width - 76, 42), Qt.AlignLeft | Qt.TextWordWrap, f'"{data.last_excuse}"')
    y += 48

    divider(y)
    y += 16

    score_col = "#22c55e" if data.dignity_score >= 75 else ("#f59e0b" if data.dignity_score >= 40 else "#ef4444")
    p.setFont(mono_hdr)
    p.setPen(QColor(score_col))
    p.drawText(QRectF(32, y, width - 64, 28), Qt.AlignCenter, f"DIGNITY SCORE: {data.dignity_score} / 100")
    y += 28

    p.setFont(mono_bold)
    p.setPen(QColor("#fca5a5") if data.dignity_score < 55 else QColor("#86efac"))
    p.drawText(QRectF(32, y, width - 64, 24), Qt.AlignCenter, data.dignity_rank)

    p.end()
    return img


def copy_shame_receipt_to_clipboard(data: ShameReceiptData, save_path: Optional[Path] = None) -> QImage:
    img = render_shame_receipt_image(data)
    clipboard = QApplication.clipboard()
    if clipboard is not None:
        clipboard.setImage(img)
    if save_path is not None:
        try:
            save_path.parent.mkdir(parents=True, exist_ok=True)
            img.save(str(save_path), "PNG")
        except Exception:
            pass
    return img
