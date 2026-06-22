"""
main.py
=======
Entry point for the Mujahid Foods POS desktop application.

Run with:  python main.py

This script:
  1. Creates the QApplication
  2. Applies the Warm Food Brand stylesheet
  3. Initializes the database (creates schema + seeds data on first run)
  4. Shows the main window
"""
from __future__ import annotations

import sys
import traceback

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication, QMessageBox

from config import APP_NAME, APP_VERSION
from database.db_manager import get_db            # noqa: F401  (init side-effect)
from ui.main_window import MainWindow
from ui.styles import get_stylesheet


def setup_application() -> QApplication:
    """Create and configure the QApplication."""
    # High DPI support (Qt6 enables this by default, but be explicit)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("Mujahid Foods")

    # Default font
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    # Apply theme
    app.setStyleSheet(get_stylesheet())
    return app


def main():
    try:
        # Initialize DB (this also seeds if first run)
        get_db()
    except Exception as exc:
        # Critical: cannot proceed without DB
        app = QApplication(sys.argv)
        QMessageBox.critical(
            None, "Database Error",
            f"Failed to initialize database:\n{exc}\n\n"
            "The application cannot continue.")
        traceback.print_exc()
        sys.exit(1)

    app = setup_application()
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
