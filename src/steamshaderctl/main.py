from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from steamshaderctl.gui.window import MainWindow
from steamshaderctl.utils.logging import setup_logging


def main() -> int:
    setup_logging()

    app = QApplication(sys.argv)
    app.setApplicationName("SteamShaderCtl")
    app.setOrganizationName("SteamShaderCtl")

    stylesheet_path = Path(__file__).parent / "gui" / "styles.qss"
    try:
        stylesheet = stylesheet_path.read_text(encoding="utf-8")
    except OSError:
        stylesheet = ""

    if stylesheet:
        app.setStyleSheet(stylesheet)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
