"""
ui/order_view.py
================
Order entry screen — the heart of the POS.

Layout:
  +---------------------------+----------------------------+
  |  LEFT:  Menu grid         | RIGHT:  Current cart       |
  |   category filter tabs    |   - queue # preview        |
  |   6-up tile grid          |   - line items table       |
  |   tap to add              |   - qty + / -              |
  |                           |   - subtotal / tax / total |
  |                           |   - payment method         |
  |                           |   - Confirm & Print button |
  +---------------------------+----------------------------+

Tap a menu tile → adds 1 unit to cart.
Adjust qty in cart with +/- buttons.
"Confirm Order" creates the order, prints the receipt, shows queue #.
"""
from __future__ import annotations

from datetime import datetime

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QFrame, QGridLayout, QTabWidget,
                              QTableWidget, QTableWidgetItem, QHeaderView,
                              QMessageBox, QComboBox, QLineEdit, QSplitter,
                              QScrollArea, QSizePolicy, QSpinBox)

from config import COLORS
from database.db_manager import get_db
from models.menu import get_categories, get_menu_items, MenuItem
from models.order import create_order, Order
from utils.helpers import format_money, format_money_plain
from utils.receipt_printer import print_receipt


class MenuTile(QPushButton):
    """A single menu item tile — large, tappable, shows name + price."""

    def __init__(self, item: MenuItem, on_click):
        super().__init__()
        self.item = item
        self.setProperty("variant", "tile")
        self.setMinimumHeight(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Rich text via HTML
        self.setText("")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(2)
        name = QLabel(item.name)
        name.setStyleSheet("font-size: 13px; font-weight: 600; color: #212121;")
        name.setWordWrap(True)
        layout.addWidget(name)
        if item.description:
            desc = QLabel(item.description)
            desc.setStyleSheet("font-size: 10px; color: #757575;")
            desc.setWordWrap(True)
            layout.addWidget(desc)
        layout.addStretch()
        price = QLabel(format_money(item.price))
        price.setStyleSheet(
            f"font-size: 15px; font-weight: 700; color: {COLORS['primary']};")
        price.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(price)

        self.clicked.connect(lambda: on_click(item))


class OrderView(QWidget):
    """Order entry screen."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        # cart: list of {item: MenuItem, qty: int}
        self.cart: list[dict] = []
        self._build_ui()
        self._reload_menu()

    # ---- UI --------------------------------------------------------
    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # LEFT: menu panel
        left = QFrame()
        left.setProperty("variant", "card")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 12)
        ll.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("New Order")
        title.setProperty("role", "title")
        header.addWidget(title)
        header.addStretch()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("🔍  Search menu...")
        self.search_edit.setMinimumWidth(220)
        self.search_edit.textChanged.connect(self._on_search)
        header.addWidget(self.search_edit)
        ll.addLayout(header)

        # Category tabs
        self.cat_tabs = QTabWidget()
        self.cat_tabs.setDocumentMode(True)
        self.cat_tabs.currentChanged.connect(self._on_category_changed)
        ll.addWidget(self.cat_tabs, 1)

        # Menu grid container — we re-populate it on tab/search change
        self.menu_scroll = QScrollArea()
        self.menu_scroll.setWidgetResizable(True)
        self.menu_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.menu_container = QWidget()
        self.menu_grid = QGridLayout(self.menu_container)
        self.menu_grid.setSpacing(8)
        self.menu_grid.setContentsMargins(4, 4, 4, 4)
        self.menu_scroll.setWidget(self.menu_container)
        ll.addWidget(self.menu_scroll, 3)

        # RIGHT: cart panel
        right = QFrame()
        right.setProperty("variant", "card")
        right.setMinimumWidth(380)
        right.setMaximumWidth(440)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 14, 14, 14)
        rl.setSpacing(10)

        cart_title = QLabel("🛒  Current Order")
        cart_title.setProperty("role", "subtitle")
        rl.addWidget(cart_title)

        # Queue preview
        self.queue_preview = QLabel("Queue #: ?")
        self.queue_preview.setStyleSheet(
            f"font-size: 16px; font-weight: bold; color: {COLORS['primary']};"
            f"background-color: #FFF3E0; padding: 8px; border-radius: 4px;"
            f"border-left: 4px solid {COLORS['primary']};")
        rl.addWidget(self.queue_preview)

        # Cart table
        self.cart_table = QTableWidget(0, 4)
        self.cart_table.setHorizontalHeaderLabels(
            ["Item", "Qty", "Price", "Total"])
        self.cart_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        self.cart_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents)
        self.cart_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents)
        self.cart_table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents)
        self.cart_table.verticalHeader().setVisible(False)
        self.cart_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.cart_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows)
        rl.addWidget(self.cart_table, 1)

        # Cart controls
        ctrl_row = QHBoxLayout()
        self.clear_btn = QPushButton("🗑  Clear")
        self.clear_btn.setProperty("variant", "danger")
        self.clear_btn.clicked.connect(self._clear_cart)
        ctrl_row.addWidget(self.clear_btn)
        ctrl_row.addStretch()
        self.remove_btn = QPushButton("−  Remove Item")
        self.remove_btn.setProperty("variant", "ghost")
        self.remove_btn.clicked.connect(self._remove_selected)
        ctrl_row.addWidget(self.remove_btn)
        rl.addLayout(ctrl_row)

        # Totals
        totals_frame = QFrame()
        totals_frame.setStyleSheet(
            f"QFrame {{ background-color: {COLORS['bg']}; "
            f"border-radius: 4px; padding: 8px; }}")
        tl = QVBoxLayout(totals_frame)
        tl.setContentsMargins(10, 8, 10, 8)
        tl.setSpacing(4)

        self.subtotal_label = QLabel("Subtotal:  Rs. 0")
        self.tax_label      = QLabel("Tax (0.0%):  Rs. 0")
        self.tax_label.setProperty("role", "muted")
        self.total_label = QLabel("TOTAL:  Rs. 0")
        self.total_label.setStyleSheet(
            f"font-size: 20px; font-weight: 800; color: {COLORS['primary']};")
        tl.addWidget(self.subtotal_label)
        tl.addWidget(self.tax_label)
        tl.addWidget(self.total_label)
        rl.addWidget(totals_frame)

        # Payment method
        pay_row = QHBoxLayout()
        pay_lbl = QLabel("Payment:")
        pay_row.addWidget(pay_lbl)
        self.payment_combo = QComboBox()
        self.payment_combo.addItems(["Cash", "Card", "Mobile"])
        pay_row.addWidget(self.payment_combo, 1)
        rl.addLayout(pay_row)

        # Notes
        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Order notes (optional)...")
        rl.addWidget(self.notes_edit)

        # Confirm button
        self.confirm_btn = QPushButton("✅  Confirm & Print Receipt")
        self.confirm_btn.setMinimumHeight(48)
        self.confirm_btn.setStyleSheet(
            f"font-size: 15px; font-weight: 700; background-color: {COLORS['success']};"
            f"color: white; border-radius: 6px;")
        self.confirm_btn.clicked.connect(self._confirm_order)
        rl.addWidget(self.confirm_btn)

        # Assemble
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        splitter.setHandleWidth(2)
        root.addWidget(splitter, 1)

    # ---- menu loading ----------------------------------------------
    def _reload_menu(self):
        """Populate category tabs (and trigger a grid refresh)."""
        self.cat_tabs.clear()
        self._cat_widgets = {}

        # "All" tab
        all_tab = QWidget()
        self.cat_tabs.addTab(all_tab, "All")
        self._cat_widgets[None] = all_tab

        for cat in get_categories():
            tab = QWidget()
            self.cat_tabs.addTab(tab, cat.name)
            self._cat_widgets[cat.id] = tab

        # Refresh the grid for the first tab
        self._populate_grid()

    def _current_category(self) -> int | None:
        idx = self.cat_tabs.currentIndex()
        if idx == 0:
            return None  # "All"
        # Re-fetch categories in tab order
        cats = get_categories()
        if idx - 1 < len(cats):
            return cats[idx - 1].id
        return None

    def _on_category_changed(self, _idx: int):
        self._populate_grid()

    def _on_search(self, _text: str):
        self._populate_grid()

    def _populate_grid(self):
        """Re-render the menu grid based on active category + search text."""
        # Clear existing
        while self.menu_grid.count():
            w = self.menu_grid.takeAt(0).widget()
            if w is not None:
                w.deleteLater()

        cat_id = self._current_category()
        search = self.search_edit.text().strip().lower()
        items = get_menu_items(category_id=cat_id, active_only=True)
        if search:
            items = [i for i in items
                     if search in i.name.lower()
                     or search in (i.description or "").lower()]

        cols = 3
        for i, item in enumerate(items):
            r, c = divmod(i, cols)
            tile = MenuTile(item, self._add_to_cart)
            self.menu_grid.addWidget(tile, r, c)

        # Add a stretch row so tiles don't explode vertically when few items
        self.menu_grid.setRowStretch((len(items) - 1) // cols + 1, 1)

        # Update queue preview
        try:
            from models.order import get_today_orders
            next_q = len(get_today_orders()) + 1
            self.queue_preview.setText(f"Next Queue #:  {next_q}")
        except Exception:
            self.queue_preview.setText("Queue #: ?")

    # ---- cart operations -------------------------------------------
    def _add_to_cart(self, item: MenuItem):
        # If already in cart, increment
        for entry in self.cart:
            if entry["item"].id == item.id:
                entry["qty"] += 1
                self._refresh_cart()
                return
        self.cart.append({"item": item, "qty": 1})
        self._refresh_cart()

    def _remove_selected(self):
        row = self.cart_table.currentRow()
        if row < 0 or row >= len(self.cart):
            return
        del self.cart[row]
        self._refresh_cart()

    def _clear_cart(self):
        if not self.cart:
            return
        if QMessageBox.question(
            self, "Clear Cart",
            "Remove all items from the current order?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self.cart.clear()
        self._refresh_cart()

    def _refresh_cart(self):
        # Block signals while we rebuild so cellChanged doesn't fire
        self.cart_table.blockSignals(True)
        self.cart_table.setRowCount(len(self.cart))
        for i, entry in enumerate(self.cart):
            item = entry["item"]
            qty = entry["qty"]
            line_total = item.price * qty
            self.cart_table.setItem(i, 0, QTableWidgetItem(item.name))

            # Qty spinbox — editable in-cell
            spin = QSpinBox()
            spin.setRange(1, 999)
            spin.setValue(qty)
            spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
            spin.valueChanged.connect(
                lambda val, idx=i: self._on_qty_changed(idx, val))
            self.cart_table.setCellWidget(i, 1, spin)

            self.cart_table.setItem(i, 2, QTableWidgetItem(format_money(item.price)))
            self.cart_table.setItem(i, 3, QTableWidgetItem(format_money(line_total)))

        self.cart_table.setColumnWidth(1, 70)
        self.cart_table.blockSignals(False)
        self._recalculate()

    def _on_qty_changed(self, row_idx: int, new_qty: int):
        """Spinbox in cart changed — update the cart list and totals."""
        if 0 <= row_idx < len(self.cart):
            self.cart[row_idx]["qty"] = new_qty
            # Update line total cell
            item = self.cart[row_idx]["item"]
            self.cart_table.setItem(
                row_idx, 3, QTableWidgetItem(format_money(item.price * new_qty)))
            self._recalculate()

    def _recalculate(self):
        subtotal = sum(e["item"].price * e["qty"] for e in self.cart)
        tax_rate = get_db().get_tax_rate()
        tax = round(subtotal * tax_rate / 100.0, 2)
        total = subtotal + tax

        self.subtotal_label.setText(f"Subtotal:  {format_money(subtotal)}")
        self.tax_label.setText(f"Tax ({tax_rate:.2f}%):  {format_money(tax)}")
        self.total_label.setText(f"TOTAL:  {format_money(total)}")

    # ---- confirm ---------------------------------------------------
    def _confirm_order(self):
        if not self.cart:
            QMessageBox.warning(self, "Empty Cart",
                                "Please add at least one item to the order.")
            return

        # Build items list for create_order
        items_data = [(e["item"].id, e["item"].name, e["item"].price, e["qty"])
                      for e in self.cart]
        tax_rate = get_db().get_tax_rate()
        payment = self.payment_combo.currentText()
        notes = self.notes_edit.text().strip()

        try:
            order = create_order(items_data, tax_rate=tax_rate,
                                 payment_method=payment, notes=notes)
        except Exception as exc:
            QMessageBox.critical(self, "Order Failed",
                                 f"Could not create order:\n{exc}")
            return

        # Print receipt
        printed = print_receipt(order, thermal=True, parent=self)
        if not printed:
            # Offer to retry with standard printer
            retry = QMessageBox.question(
                self, "Receipt Not Printed",
                "The receipt was not printed. Order was still created "
                f"(Queue # {order.queue_number}).\n\n"
                "Retry printing with a different printer?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes)
            if retry == QMessageBox.StandardButton.Yes:
                print_receipt(order, thermal=False, parent=self)

        # Success message
        QMessageBox.information(
            self, "Order Confirmed",
            f"✅ Order placed!\n\nQueue Number: {order.queue_number}\n"
            f"Total: {format_money(order.total)}\n\n"
            "Please proceed to the Queue screen to track this order.")

        # Reset
        self.cart.clear()
        self.notes_edit.clear()
        self._refresh_cart()
        self._populate_grid()  # refresh queue preview

        # Refresh dashboard
        self.main_window.refresh_dashboard()
