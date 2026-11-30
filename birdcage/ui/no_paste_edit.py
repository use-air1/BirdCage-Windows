from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QPlainTextEdit


class NoPasteTextEdit(QPlainTextEdit):
    """Text input that blocks Ctrl+V, Shift+Insert, context-menu Paste, and drag-and-drop."""

    pasteAttempted = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(False)

    def _reject_paste(self) -> None:
        QApplication.beep()
        self.pasteAttempted.emit()

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Paste):
            self._reject_paste()
            return
        if (event.modifiers() & Qt.ControlModifier) and event.key() == Qt.Key_V:
            self._reject_paste()
            return
        if (event.modifiers() & Qt.ShiftModifier) and event.key() == Qt.Key_Insert:
            self._reject_paste()
            return
        super().keyPressEvent(event)

    def insertFromMimeData(self, source):
        self._reject_paste()

    def canInsertFromMimeData(self, source):
        return False

    def dragEnterEvent(self, event):
        self._reject_paste()
        event.ignore()

    def dropEvent(self, event):
        self._reject_paste()
        event.ignore()

    def contextMenuEvent(self, event):
        menu = self.createStandardContextMenu()
        for action in menu.actions():
            if "paste" in action.text().lower():
                action.triggered.disconnect()
                action.setEnabled(True)
                action.triggered.connect(self._reject_paste)
        menu.exec(event.globalPos())
