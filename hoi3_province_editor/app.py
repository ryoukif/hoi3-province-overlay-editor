from __future__ import annotations

import sys
from PyQt6.QtWidgets import QApplication

from .main_window import ProvinceEditorMainWindow


def main() -> int:
    app = QApplication(sys.argv)
    window = ProvinceEditorMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
