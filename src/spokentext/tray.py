"""System tray icon and menu wiring."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon


def _colored_icon(color_hex: str) -> QIcon:
    pixmap = QPixmap(24, 24)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setBrush(QColor(color_hex))
    painter.setPen(QColor("#202020"))
    painter.drawEllipse(3, 3, 18, 18)
    painter.end()
    return QIcon(pixmap)


class TrayController(QObject):
    """Controls tray visuals and user actions."""

    start_stop_requested = Signal()
    settings_requested = Signal()
    quit_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.idle_icon = _colored_icon("#3d8bfd")
        self.loading_icon = _colored_icon("#facc15")
        self.recording_icon = _colored_icon("#ef4444")

        self.tray = QSystemTrayIcon(self.idle_icon)
        self.tray.setToolTip("SpokenText")

        menu = QMenu()
        self.toggle_action = QAction("Start Recording")
        self.settings_action = QAction("Settings")
        self.quit_action = QAction("Quit")

        self.toggle_action.triggered.connect(self.start_stop_requested)
        self.settings_action.triggered.connect(self.settings_requested)
        self.quit_action.triggered.connect(self.quit_requested)

        menu.addAction(self.toggle_action)
        menu.addAction(self.settings_action)
        menu.addSeparator()
        menu.addAction(self.quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda *_: None)

    def show(self) -> None:
        """Display tray icon."""
        self.tray.show()

    def set_recording(self, is_recording: bool) -> None:
        """Update icon color and action text."""
        self.tray.setIcon(self.recording_icon if is_recording else self.idle_icon)
        self.toggle_action.setText("Stop Recording" if is_recording else "Start Recording")

    def set_loading(self, is_loading: bool) -> None:
        """Temporarily show model-loading state before recording starts."""
        if is_loading:
            self.tray.setIcon(self.loading_icon)
            self.toggle_action.setText("Loading model...")
            return
        if self.toggle_action.text() == "Loading model...":
            self.toggle_action.setText("Start Recording")

