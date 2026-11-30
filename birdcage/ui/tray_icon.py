from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def make_tray_icon(is_blocked: bool) -> QIcon:
    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)

    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing, True)

    if is_blocked:
        accent = QColor("#22c55e")
        bird_color = QColor("#86efac")
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(bird_color))
        p.drawEllipse(QRectF(21, 30, 20, 14))
        p.drawEllipse(QRectF(34, 24, 10, 10))
        beak = QPainterPath()
        beak.moveTo(43, 28)
        beak.lineTo(49, 30)
        beak.lineTo(43, 32)
        beak.closeSubpath()
        p.drawPath(beak)

        pen = QPen(accent, 4.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)

        cage = QPainterPath()
        cage.moveTo(10, 54)
        cage.lineTo(10, 31)
        cage.arcTo(QRectF(10, 10, 44, 42), 180, -180)
        cage.lineTo(54, 54)
        cage.closeSubpath()
        p.drawPath(cage)

        p.setPen(QPen(accent, 3.2))
        p.drawEllipse(QRectF(27, 2.5, 10, 8))

        bar_pen = QPen(accent, 3.2, Qt.SolidLine, Qt.RoundCap)
        p.setPen(bar_pen)
        p.drawLine(QPointF(22, 54), QPointF(22, 13))
        p.drawLine(QPointF(32, 54), QPointF(32, 10))
        p.drawLine(QPointF(42, 54), QPointF(42, 13))
    else:
        accent = QColor("#f97316")
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(accent))
        p.drawEllipse(QRectF(14, 26, 28, 18))
        p.drawEllipse(QRectF(36, 17, 14, 14))
        wing = QPainterPath()
        wing.moveTo(22, 29)
        wing.quadTo(12, 12, 34, 24)
        wing.closeSubpath()
        p.drawPath(wing)
        tail = QPainterPath()
        tail.moveTo(16, 36)
        tail.lineTo(4, 44)
        tail.lineTo(14, 44)
        tail.closeSubpath()
        p.drawPath(tail)
        beak = QPainterPath()
        beak.moveTo(49, 22)
        beak.lineTo(59, 25)
        beak.lineTo(49, 28)
        beak.closeSubpath()
        p.drawPath(beak)

    p.end()
    return QIcon(pixmap)
