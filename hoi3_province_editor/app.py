from __future__ import annotations

import sys
from pathlib import Path

from .main_window import ProvinceEditorMainWindow
from .qt import QApplication, QIcon, QSettings


def main() -> int:
    app = QApplication(sys.argv)
    if getattr(sys, "frozen", False):
        app.setWindowIcon(QIcon(str(Path(__file__).with_name("editor.ico"))))
    settings = None
    if "--portable" in app.arguments():
        launcher = sys.executable if getattr(sys, "frozen", False) else sys.argv[0]
        path = Path(launcher).resolve().with_name("editor.ini")
        settings = QSettings(str(path), QSettings.Format.IniFormat)
    window = ProvinceEditorMainWindow(settings=settings)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
