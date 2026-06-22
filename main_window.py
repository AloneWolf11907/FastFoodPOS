"""
ui/main_window.py
=================
Main application shell.

Layout:
  +--------------------------------------------------+
  |  Top bar:  Mujahid Foods POS  |  user ·  clock    |
  +----------+---------------------------------------+
  | Sidebar  |  Stacked content (current view)        |
  |  - Dash  |                                        |
  |  - Order  |                                       |
  |  - Queue  |                                       |
  |  - Menu   |                                       |
  |  - Reports|                                       |
  |  - Settings                                       |
  +----------+---------------------------------------+
  |  Status bar: DB status · queue count · time      |
  +--------------------------------------------------+

Admin-protected views (Menu / Reports / Settings) require login. Once
authenticated, the session persists until logout or app exit.
"""
from __future__ import annotations

from datetime import datetime

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QFont, QIcon
from PyQt6.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
                              QLabel, QListWidget, QListWidgetItem,
                              QStackedWidget, QStatusBar, QPushButton,
                              QFrame, QSizePolicy, QMessageBox)

from config import APP_NAME, COLORS, RESTAURANT_NAME
from models.user import User
from ui.login_dialog import LoginDialog


class TopBar(QFrame):
    """Branded top bar with restaurant name + live clock."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(56)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['primary_dark']};
                border: none;
            }}
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(20, 8, 20, 8)
        lay.setSpacing(12)

        self.brand_label = QLabel(f"🍔  {RESTAURANT_NAME}  POS")
        self.brand_label.setStyleSheet(
            "color: white; font-size: 18px; font-weight: bold;")
        lay.addWidget(self.brand_label)

        lay.addStretch()

        self.user_label = QLabel("")
        self.user_label.setStyleSheet("color: #FFCCBC; font-size: 12px;")
        lay.addWidget(self.user_label)

        self.clock_label = QLabel("")
        self.clock_label.setStyleSheet(
            "color: white; font-size: 13px; font-weight: 600;")
        lay.addWidget(self.clock_label)

        # Live clock
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def set_user(self, user: User | None):
        if user:
            self.user_label.setText(f"👤 {user.username}  |  ")
        else:
            self.user_label.setText("👤 Not signed in  |  ")

    def _tick(self):
        now = datetime.now()
        self.clock_label.setText(now.strftime("%a, %d %b %Y  ·  %I:%M:%S %p"))


class MainWindow(QMainWindow):
    """Main application window."""

    # Sidebar entries: (label_text, view_key, requires_admin)
    SIDEBAR_ITEMS = [
        ("🏠  Dashboard",   "dashboard", False),
        ("🧾  New Order",    "order",     False),
        ("📋  Queue",        "queue",     False),
        ("🍔  Menu",         "menu",      True),
        ("📊  Reports",      "reports",   True),
        ("⚙️  Settings",     "settings",  True),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}  ·  {RESTAURANT_NAME}")
        self.resize(1280, 800)
        self.setMinimumSize(1100, 700)

        # Session
        self.current_user: User | None = None

        # Views (lazy-built to avoid import cycles during startup)
        self._views: dict[str, QWidget] = {}

        self._build_ui()
        self._refresh_status_bar()

    # ---- UI construction -------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top bar
        self.top_bar = TopBar(self)
        self.top_bar.set_user(None)
        root.addWidget(self.top_bar)

        # Body: sidebar + stacked content
        body = QWidget()
        body_lay = QHBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(0)

        self.sidebar = QListWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(220)
        for label, key, _ in self.SIDEBAR_ITEMS:
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.sidebar.addItem(item)
        body_lay.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        body_lay.addWidget(self.stack, 1)

        root.addWidget(body, 1)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready.")

        # Now that everything is built, wire up the sidebar and load
        # the initial dashboard view.
        self.sidebar.currentRowChanged.connect(self._on_sidebar_changed)
        self.sidebar.setCurrentRow(0)
        # Explicit initial load (currentRowChanged may not fire when
        # the previous row was -1)
        self._on_sidebar_changed(0)

    # ---- view management -------------------------------------------
    def _get_or_create_view(self, key: str) -> QWidget:
        """Lazily build and cache a view."""
        if key in self._views:
            return self._views[key]

        # Import here to avoid circular imports at module load time.
        from ui.dashboard_view import DashboardView
        from ui.order_view import OrderView
        from ui.queue_view import QueueView
        from ui.menu_view import MenuView
        from ui.reports_view import ReportsView
        from ui.settings_view import SettingsView

        view_map = {
            "dashboard": DashboardView,
            "order":     OrderView,
            "queue":     QueueView,
            "menu":      MenuView,
            "reports":   ReportsView,
            "settings":  SettingsView,
        }
        cls = view_map[key]
        view = cls(self)
        self._views[key] = view
        self.stack.addWidget(view)
        return view

    def _on_sidebar_changed(self, row: int):
        if row < 0:
            return
        item = self.sidebar.item(row)
        key = item.data(Qt.ItemDataRole.UserRole)
        requires_admin = next(
            (req for _, k, req in self.SIDEBAR_ITEMS if k == key), False)

        if requires_admin and self.current_user is None:
            user = LoginDialog.login(self, f"Admin Login — {item.text().strip()}")
            if user is None:
                # Re-select the previously visible view
                prev_widget = self.stack.currentWidget()
                for i in range(self.sidebar.count()):
                    if self._views.get(self.sidebar.item(i).data(
                            Qt.ItemDataRole.UserRole)) is prev_widget:
                        self.sidebar.blockSignals(True)
                        self.sidebar.setCurrentRow(i)
                        self.sidebar.blockSignals(False)
                        break
                return
            self.current_user = user
            self.top_bar.set_user(user)
            self.status_bar.showMessage(f"Logged in as {user.username}", 4000)

        view = self._get_or_create_view(key)
        self.stack.setCurrentWidget(view)

        # Give views a chance to refresh on show
        if hasattr(view, "on_show"):
            try:
                view.on_show()
            except Exception as exc:
                QMessageBox.warning(self, "View Error",
                                    f"Failed to load view:\n{exc}")

        self._refresh_status_bar()

    # ---- helpers ---------------------------------------------------
    def _refresh_status_bar(self):
        try:
            from models.order import get_active_orders
            n = len(get_active_orders())
            self.status_bar.showMessage(f"Active orders in queue: {n}")
        except Exception:
            self.status_bar.showMessage("Ready.")

    # ---- public API ------------------------------------------------
    def logout(self):
        self.current_user = None
        self.top_bar.set_user(None)
        self.status_bar.showMessage("Logged out.", 3000)
        # Return to dashboard
        self.sidebar.setCurrentRow(0)

    def refresh_dashboard(self):
        """Called after an order is placed to refresh the dashboard."""
        if "dashboard" in self._views:
            try:
                self._views["dashboard"].on_show()
            except Exception:
                pass
