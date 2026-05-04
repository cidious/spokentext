"""SpokenText application entry point."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from spokentext.app_controller import AppController


def main() -> int:
    """Launch tray app and enter Qt event loop."""
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    controller = AppController(app)
    controller.start()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

