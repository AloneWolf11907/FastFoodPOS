"""
ui/settings_view.py
===================
Application settings (admin only).

Sections:
  1) Restaurant Information — name, tagline, address, phone, email,
     thank-you message (printed on receipts)
  2) Tax Rate — percentage applied to each order
  3) Account — change admin password
  4) Session — logout button

All values persist to the `settings` table (key/value store).
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QFrame, QFormLayout, QLineEdit,
                              QMessageBox, QGroupBox, QDoubleSpinBox,
                              QInputDialog)

from config import COLORS, DEFAULT_TAX_RATE
from database.db_manager import get_db
from models.user import change_password
from utils.helpers import is_valid_price


class SettingsView(QWidget):
    """Settings screen (admin only)."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self._build_ui()
        self._load_values()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        title = QLabel("Settings")
        title.setProperty("role", "title")
        root.addWidget(title)

        # ---- Restaurant info group ----
        info_grp = QGroupBox("Restaurant Information")
        info_form = QFormLayout(info_grp)
        info_form.setSpacing(8)

        self.name_edit    = QLineEdit()
        self.tagline_edit = QLineEdit()
        self.address_edit = QLineEdit()
        self.phone_edit   = QLineEdit()
        self.email_edit   = QLineEdit()
        self.thanks_edit  = QLineEdit()

        info_form.addRow("Name:",           self.name_edit)
        info_form.addRow("Tagline:",        self.tagline_edit)
        info_form.addRow("Address:",        self.address_edit)
        info_form.addRow("Phone:",          self.phone_edit)
        info_form.addRow("Email:",          self.email_edit)
        info_form.addRow("Receipt footer:", self.thanks_edit)
        save_info_btn = QPushButton("💾  Save Restaurant Info")
        save_info_btn.setProperty("variant", "accent")
        save_info_btn.clicked.connect(self._save_info)
        info_form.addRow(save_info_btn)
        root.addWidget(info_grp)

        # ---- Tax + system group ----
        tax_grp = QGroupBox("Tax & Financial")
        tax_form = QFormLayout(tax_grp)
        tax_form.setSpacing(8)
        self.tax_spin = QDoubleSpinBox()
        self.tax_spin.setRange(0.0, 100.0)
        self.tax_spin.setDecimals(2)
        self.tax_spin.setSingleStep(0.5)
        self.tax_spin.setSuffix(" %")
        tax_form.addRow("Tax Rate:", self.tax_spin)
        save_tax_btn = QPushButton("💾  Save Tax Rate")
        save_tax_btn.setProperty("variant", "accent")
        save_tax_btn.clicked.connect(self._save_tax)
        tax_form.addRow(save_tax_btn)
        root.addWidget(tax_grp)

        # ---- Account group ----
        acct_grp = QGroupBox("Admin Account")
        acct_form = QFormLayout(acct_grp)
        acct_form.setSpacing(8)
        self.current_user_lbl = QLabel("")
        self.current_user_lbl.setStyleSheet("font-weight: 600;")
        acct_form.addRow("Current user:", self.current_user_lbl)
        change_pw_btn = QPushButton("🔑  Change Password")
        change_pw_btn.setProperty("variant", "accent")
        change_pw_btn.clicked.connect(self._change_password)
        acct_form.addRow(change_pw_btn)
        root.addWidget(acct_grp)

        root.addStretch()

        # ---- Logout ----
        bottom_row = QHBoxLayout()
        bottom_row.addStretch()
        self.logout_btn = QPushButton("🚪  Logout")
        self.logout_btn.setProperty("variant", "danger")
        self.logout_btn.clicked.connect(self._logout)
        bottom_row.addWidget(self.logout_btn)
        root.addLayout(bottom_row)

    # ---- data load -------------------------------------------------
    def on_show(self):
        self._load_values()

    def _load_values(self):
        db = get_db()
        self.name_edit.setText   (db.get_setting("restaurant_name", ""))
        self.tagline_edit.setText(db.get_setting("restaurant_tagline", ""))
        self.address_edit.setText(db.get_setting("restaurant_address", ""))
        self.phone_edit.setText  (db.get_setting("restaurant_phone", ""))
        self.email_edit.setText  (db.get_setting("restaurant_email", ""))
        self.thanks_edit.setText (db.get_setting("thank_you_message", ""))
        try:
            self.tax_spin.setValue(float(db.get_setting("tax_rate",
                                                         str(DEFAULT_TAX_RATE))))
        except (ValueError, TypeError):
            self.tax_spin.setValue(DEFAULT_TAX_RATE)

        if self.main_window.current_user:
            self.current_user_lbl.setText(
                f"{self.main_window.current_user.username}  "
                f"(since {self.main_window.current_user.created_at[:10]})")
        else:
            self.current_user_lbl.setText("Not signed in")

    # ---- save handlers --------------------------------------------
    def _save_info(self):
        db = get_db()
        try:
            db.set_setting("restaurant_name",    self.name_edit.text().strip())
            db.set_setting("restaurant_tagline", self.tagline_edit.text().strip())
            db.set_setting("restaurant_address", self.address_edit.text().strip())
            db.set_setting("restaurant_phone",   self.phone_edit.text().strip())
            db.set_setting("restaurant_email",   self.email_edit.text().strip())
            db.set_setting("thank_you_message",  self.thanks_edit.text().strip())
            QMessageBox.information(self, "Saved",
                                    "Restaurant information saved.\n"
                                    "New receipts will use these values.")
        except Exception as exc:
            QMessageBox.critical(self, "Save Failed", str(exc))

    def _save_tax(self):
        rate = self.tax_spin.value()
        try:
            get_db().set_setting("tax_rate", str(rate))
            QMessageBox.information(self, "Saved",
                                    f"Tax rate set to {rate:.2f}%.\n"
                                    "New orders will use this rate.")
        except Exception as exc:
            QMessageBox.critical(self, "Save Failed", str(exc))

    def _change_password(self):
        if not self.main_window.current_user:
            QMessageBox.warning(self, "Not Signed In",
                                "Please log in first.")
            return
        # Prompt for new password (twice for confirmation)
        pw1, ok1 = QInputDialog.getText(self, "New Password",
                                         "Enter new password:",
                                         QLineEdit.EchoMode.Password)
        if not ok1 or not pw1:
            return
        if len(pw1) < 4:
            QMessageBox.warning(self, "Too Short",
                                "Password must be at least 4 characters.")
            return
        pw2, ok2 = QInputDialog.getText(self, "Confirm Password",
                                         "Re-enter new password:",
                                         QLineEdit.EchoMode.Password)
        if not ok2 or pw2 != pw1:
            QMessageBox.warning(self, "Mismatch",
                                "Passwords do not match.")
            return
        try:
            change_password(self.main_window.current_user.id, pw1)
            QMessageBox.information(self, "Changed",
                                    "Password changed successfully.")
        except Exception as exc:
            QMessageBox.critical(self, "Failed", str(exc))

    def _logout(self):
        self.main_window.logout()
