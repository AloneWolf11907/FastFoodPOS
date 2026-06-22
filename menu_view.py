"""
ui/menu_view.py
===============
Menu management — full CRUD for menu items.

Features:
  - Table view of all items (active + inactive) with category filter
  - "Add Item" → opens a dialog with name, category, price, description,
    is_active fields, with full input validation
  - "Edit Item" → opens the same dialog pre-populated
  - "Delete Item" → soft-delete (sets is_active=0) — preserves order history
  - "View Sales" → opens a dialog showing units sold today / month / year / all-time

All DB operations use parameterized queries (in models/menu.py).
Input validation:
  - Name: non-empty
  - Category: must be selected
  - Price: must be a non-negative number
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QFrame, QTableWidget,
                              QTableWidgetItem, QHeaderView, QMessageBox,
                              QDialog, QFormLayout, QLineEdit, QComboBox,
                              QTextEdit, QCheckBox, QDialogButtonBox,
                              QTabWidget, QInputDialog)

from config import COLORS
from database.db_manager import get_db
from models.menu import (get_categories, get_menu_items, MenuItem,
                         add_menu_item, update_menu_item, delete_menu_item,
                         get_menu_item, get_sales_count)
from utils.helpers import format_money, is_valid_price, is_non_empty_str


# ======================================================================
# Item editor dialog (add / edit)
# ======================================================================
class ItemDialog(QDialog):
    """Add or edit a menu item."""

    def __init__(self, parent=None, item: MenuItem | None = None):
        super().__init__(parent)
        self.item = item  # None = add mode
        self.setWindowTitle("Edit Item" if item else "Add Item")
        self.setMinimumWidth(420)
        self._build_ui()
        if item:
            self._populate(item)

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        title = QLabel("Edit Menu Item" if self.item else "Add New Menu Item")
        title.setProperty("role", "subtitle")
        lay.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Zinger Burger")
        form.addRow("Name *", self.name_edit)

        self.category_combo = QComboBox()
        self._load_categories()
        form.addRow("Category *", self.category_combo)

        self.price_edit = QLineEdit()
        self.price_edit.setPlaceholderText("e.g. 350")
        form.addRow("Price (Rs.) *", self.price_edit)

        self.desc_edit = QTextEdit()
        self.desc_edit.setMaximumHeight(80)
        self.desc_edit.setPlaceholderText("Short description (optional)...")
        form.addRow("Description", self.desc_edit)

        self.active_chk = QCheckBox("Item is active (visible on order screen)")
        self.active_chk.setChecked(True)
        form.addRow("", self.active_chk)

        lay.addLayout(form)

        # Buttons
        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel)
        btn_box.button(QDialogButtonBox.StandardButton.Save).setText("Save")
        btn_box.accepted.connect(self._on_save)
        btn_box.rejected.connect(self.reject)
        lay.addWidget(btn_box)

    def _load_categories(self):
        self.category_combo.clear()
        self._cats = get_categories()
        for c in self._cats:
            self.category_combo.addItem(c.name, c.id)

    def _populate(self, item: MenuItem):
        self.name_edit.setText(item.name)
        idx = self.category_combo.findData(item.category_id)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        self.price_edit.setText(str(int(item.price)) if item.price.is_integer()
                                 else str(item.price))
        self.desc_edit.setPlainText(item.description or "")
        self.active_chk.setChecked(item.is_active)

    def _on_save(self):
        # ---- input validation ----
        name = self.name_edit.text().strip()
        if not is_non_empty_str(name):
            QMessageBox.warning(self, "Invalid Input",
                                "Item name is required.")
            self.name_edit.setFocus()
            return

        if self.category_combo.count() == 0:
            QMessageBox.warning(self, "Invalid Input",
                                "Please create a category first.")
            return

        price_str = self.price_edit.text().strip()
        if not is_valid_price(price_str):
            QMessageBox.warning(self, "Invalid Input",
                                "Price must be a non-negative number.")
            self.price_edit.setFocus()
            return
        price = float(price_str)

        cat_id = self.category_combo.currentData()
        desc = self.desc_edit.toPlainText().strip()
        is_active = self.active_chk.isChecked()

        try:
            if self.item:
                update_menu_item(self.item.id, name, cat_id, price,
                                 desc, is_active)
            else:
                add_menu_item(name, cat_id, price, desc, is_active)
        except Exception as exc:
            QMessageBox.critical(self, "Save Failed",
                                 f"Could not save item:\n{exc}")
            return

        self.accept()


# ======================================================================
# Sales detail dialog
# ======================================================================
class SalesDetailDialog(QDialog):
    """Show units sold for a single menu item across periods."""

    def __init__(self, item_id: int, parent=None):
        super().__init__(parent)
        self.item_id = item_id
        item = get_menu_item(item_id)
        self.setWindowTitle(f"Sales Detail — {item.name if item else '?'}")
        self.setMinimumWidth(360)
        self._build(item)

    def _build(self, item: MenuItem | None):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        if not item:
            lay.addWidget(QLabel("Item not found."))
            return

        name_lbl = QLabel(item.name)
        name_lbl.setStyleSheet(
            f"font-size: 18px; font-weight: bold; color: {COLORS['primary']};")
        lay.addWidget(name_lbl)

        cat_lbl = QLabel(f"Category: {item.category_name}  ·  "
                         f"Price: {format_money(item.price)}")
        cat_lbl.setProperty("role", "muted")
        lay.addWidget(cat_lbl)

        # Sales counts
        counts = get_sales_count(item.id)
        rows = [
            ("Today",       counts["today"]),
            ("This Month",  counts["this_month"]),
            ("This Year",   counts["this_year"]),
            ("All Time",    counts["all_time"]),
        ]
        for label, n in rows:
            row = QHBoxLayout()
            l = QLabel(label)
            l.setStyleSheet("font-size: 14px;")
            v = QLabel(str(n))
            v.setStyleSheet(
                f"font-size: 18px; font-weight: bold; color: {COLORS['accent_dark']};")
            v.setAlignment(Qt.AlignmentFlag.AlignRight)
            row.addWidget(l)
            row.addStretch()
            row.addWidget(v)
            lay.addLayout(row)

        # Close button
        btn = QPushButton("Close")
        btn.clicked.connect(self.accept)
        lay.addWidget(btn)


# ======================================================================
# Main Menu Management View
# ======================================================================
class MenuView(QWidget):
    """Menu management screen (admin only)."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        # Header
        header = QHBoxLayout()
        title = QLabel("Menu Management")
        title.setProperty("role", "title")
        header.addWidget(title)
        header.addStretch()

        self.show_inactive_chk = QCheckBox("Show inactive")
        self.show_inactive_chk.stateChanged.connect(self._refresh)
        header.addWidget(self.show_inactive_chk)

        self.add_btn = QPushButton("➕  Add Item")
        self.add_btn.setProperty("variant", "accent")
        self.add_btn.clicked.connect(self._add_item)
        header.addWidget(self.add_btn)
        root.addLayout(header)

        # Filter row: category dropdown
        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Filter by category:"))
        self.cat_filter = QComboBox()
        self.cat_filter.addItem("All Categories", None)
        for c in get_categories():
            self.cat_filter.addItem(c.name, c.id)
        self.cat_filter.currentIndexChanged.connect(self._refresh)
        filter_row.addWidget(self.cat_filter)
        filter_row.addStretch()
        root.addLayout(filter_row)

        # Table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Name", "Category", "Price", "Active", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch)
        for col in (0, 3, 4):
            self.table.horizontalHeader().setSectionResizeMode(
                col, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        root.addWidget(self.table, 1)

        # Action buttons row
        btn_row = QHBoxLayout()
        self.edit_btn = QPushButton("✏️  Edit Selected")
        self.edit_btn.clicked.connect(self._edit_selected)
        btn_row.addWidget(self.edit_btn)

        self.sales_btn = QPushButton("📈  View Sales")
        self.sales_btn.setProperty("variant", "ghost")
        self.sales_btn.clicked.connect(self._view_sales)
        btn_row.addWidget(self.sales_btn)

        btn_row.addStretch()

        self.delete_btn = QPushButton("🗑  Delete Selected")
        self.delete_btn.setProperty("variant", "danger")
        self.delete_btn.clicked.connect(self._delete_selected)
        btn_row.addWidget(self.delete_btn)
        root.addLayout(btn_row)

    # ---- data ------------------------------------------------------
    def on_show(self):
        self._refresh()

    def _refresh(self):
        cat_id = self.cat_filter.currentData()
        show_inactive = self.show_inactive_chk.isChecked()

        if show_inactive:
            # Fetch all (active + inactive) by going through DB directly
            from database.db_manager import get_db
            db = get_db()
            sql = """
                SELECT m.id, m.name, m.category_id, c.name AS category_name,
                       m.price, m.description, m.is_active, m.created_at
                FROM menu_items m
                JOIN categories c ON c.id = m.category_id
            """
            params: list = []
            if cat_id is not None:
                sql += " WHERE m.category_id = ?"
                params.append(cat_id)
            sql += " ORDER BY c.sort_order, m.name;"
            rows = db.query(sql, params)
            items = [MenuItem(
                id=r["id"], name=r["name"], category_id=r["category_id"],
                category_name=r["category_name"], price=r["price"],
                description=r["description"], is_active=bool(r["is_active"]),
                created_at=r["created_at"]) for r in rows]
        else:
            items = get_menu_items(category_id=cat_id, active_only=True)

        self.table.setRowCount(len(items))
        for i, it in enumerate(items):
            self.table.setItem(i, 0, QTableWidgetItem(str(it.id)))
            self.table.setItem(i, 1, QTableWidgetItem(it.name))
            self.table.setItem(i, 2, QTableWidgetItem(it.category_name))
            self.table.setItem(i, 3, QTableWidgetItem(format_money(it.price)))
            active_lbl = "Yes" if it.is_active else "No"
            active_item = QTableWidgetItem(active_lbl)
            active_item.setForeground(
                Qt.GlobalColor.green if it.is_active else Qt.GlobalColor.red)
            active_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 4, active_item)
            self.table.setItem(i, 5, QTableWidgetItem("Edit · Sales · Delete"))

    def _selected_item_id(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "No Selection",
                                    "Please select an item from the table.")
            return None
        return int(self.table.item(row, 0).text())

    # ---- actions ---------------------------------------------------
    def _add_item(self):
        dlg = ItemDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._refresh()

    def _edit_selected(self):
        item_id = self._selected_item_id()
        if item_id is None:
            return
        item = get_menu_item(item_id)
        if not item:
            QMessageBox.warning(self, "Not Found", "Item not found.")
            return
        dlg = ItemDialog(self, item=item)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._refresh()

    def _delete_selected(self):
        item_id = self._selected_item_id()
        if item_id is None:
            return
        item = get_menu_item(item_id)
        if not item:
            return
        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete '{item.name}'?\n\n"
            "This will hide the item from the order screen but keep all "
            "historical sales data intact (soft delete).",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            delete_menu_item(item_id)
            self._refresh()
        except Exception as exc:
            QMessageBox.critical(self, "Delete Failed",
                                 f"Could not delete item:\n{exc}")

    def _view_sales(self):
        item_id = self._selected_item_id()
        if item_id is None:
            return
        dlg = SalesDetailDialog(item_id, self)
        dlg.exec()
