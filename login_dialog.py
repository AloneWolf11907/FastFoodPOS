"""
ui/login_dialog.py
==================
Admin login dialog.

Shown when the user tries to access admin-protected views (Menu Management,
Reports, Settings) without an active admin session. On success, stores the
authenticated user in a session dict provided by MainWindow.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QDialog, QFormLayout, QLabel, QLineEdit,
                             QPushButton, QVBoxLayout, QHBoxLayout,
                             QMessageBox, QFrame)

from models.user import authenticate_user, User
from config import COLORS


class LoginDialog(QDialog):
    """Modal dialog that authenticates an admin user."""

    def __init__(self, parent=None, title: str = "Admin Login"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(360)
        self.authenticated_user: User | None = None
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(12)

        # Brand header
        header = QFrame()
        header.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['primary']};
                border-radius: 8px;
                padding: 12px;
            }}
        """)
        hv = QVBoxLayout(header)
        hv.setContentsMargins(12, 8, 12, 8)
        title = QLabel("🔒 Admin Login")
        title.setStyleSheet("color: white; font-size: 18px; font-weight: bold;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel("Mujahid Foods POS")
        sub.setStyleSheet("color: #FFCCBC; font-size: 11px;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hv.addWidget(title)
        hv.addWidget(sub)
        root.addWidget(header)

        # Form
        form = QFormLayout()
        form.setSpacing(10)
        self.username_edit = QLineEdit()
        self.username_edit.setPlaceholderText("Enter username")
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("Enter password")
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Username:", self.username_edit)
        form.addRow("Password:", self.password_edit)
        root.addLayout(form)

        # Hint
        hint = QLabel("Default: admin / admin123")
        hint.setStyleSheet(f"color: {COLORS['text_light']}; font-size: 11px;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(hint)

        # Buttons
        btn_row = QHBoxLayout()
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setProperty("variant", "ghost")
        self.login_btn = QPushButton("Login")
        self.login_btn.setDefault(True)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.login_btn)
        root.addLayout(btn_row)

        # Signals
        self.login_btn.clicked.connect(self._on_login)
        self.cancel_btn.clicked.connect(self.reject)
        self.password_edit.returnPressed.connect(self._on_login)
        self.username_edit.returnPressed.connect(
            lambda: self.password_edit.setFocus())

    def _on_login(self):
        username = self.username_edit.text().strip()
        password = self.password_edit.text()

        if not username or not password:
            QMessageBox.warning(self, "Missing Info",
                                "Please enter both username and password.")
            return

        user = authenticate_user(username, password)
        if user is None:
            QMessageBox.critical(self, "Login Failed",
                                 "Invalid username or password.")
            self.password_edit.clear()
            self.password_edit.setFocus()
            return

        self.authenticated_user = user
        self.accept()

    @staticmethod
    def login(parent=None, title: str = "Admin Login") -> User | None:
        """Convenience: open dialog, return User on success or None."""
        dlg = LoginDialog(parent, title)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            return dlg.authenticated_user
        return None
