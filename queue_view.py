"""
ui/queue_view.py
================
Live order queue display.

Shows all active orders (Pending / Preparing / Ready) as cards, sorted
so that Ready appears first (most urgent for the counter staff), then
Preparing, then Pending. Each card has action buttons to advance the
order through the workflow:
    Pending → Preparing → Ready → Completed
Orders can also be cancelled.

Refreshes automatically every 5 seconds via a QTimer, plus on every
on_show() call.
"""
from __future__ import annotations

from datetime import datetime

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QFrame, QScrollArea, QGridLayout,
                              QMessageBox, QSizePolicy)

from config import COLORS
from models.order import (get_active_orders, update_order_status, Order,
                          ORDER_STATUSES)
from utils.helpers import format_money, format_datetime


class OrderCard(QFrame):
    """A single order card in the queue."""

    def __init__(self, order: Order, on_action, parent=None):
        super().__init__()
        self.order = order
        self.on_action = on_action
        self._build()

    def _status_color(self, status: str) -> str:
        return {
            "Pending":   COLORS["warning"],
            "Preparing": COLORS["info"],
            "Ready":     COLORS["success"],
            "Completed": COLORS["text_light"],
            "Cancelled": COLORS["danger"],
        }.get(status, COLORS["text_light"])

    def _build(self):
        color = self._status_color(self.order.status)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['surface']};
                border: 1px solid {COLORS['border']};
                border-left: 5px solid {color};
                border-radius: 6px;
            }}
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(6)

        # Top row: queue # + status badge
        top = QHBoxLayout()
        queue_lbl = QLabel(f"#{self.order.queue_number}")
        queue_lbl.setStyleSheet(
            f"font-size: 22px; font-weight: 800; color: {COLORS['primary']};")
        top.addWidget(queue_lbl)
        top.addStretch()
        status_lbl = QLabel(self.order.status.upper())
        status_lbl.setStyleSheet(
            f"background-color: {color}; color: white; padding: 4px 10px;"
            f"border-radius: 10px; font-weight: 600; font-size: 11px;")
        top.addWidget(status_lbl)
        lay.addLayout(top)

        # Items list
        for it in self.order.items:
            line = QLabel(f"  •  {it.quantity}×  {it.name}   "
                          f"({format_money(it.line_total)})")
            line.setStyleSheet("font-size: 12px; color: #424242;")
            lay.addWidget(line)

        # Footer: time + total + action button
        foot = QHBoxLayout()
        time_str = self.order.order_date.split("T")[1][:5] if "T" in self.order.order_date else ""
        time_lbl = QLabel(f"{format_datetime(self.order.order_date)}")
        time_lbl.setStyleSheet("font-size: 10px; color: #9E9E9E;")
        foot.addWidget(time_lbl)
        foot.addStretch()
        total_lbl = QLabel(format_money(self.order.total))
        total_lbl.setStyleSheet(
            f"font-size: 15px; font-weight: 700; color: {COLORS['primary_dark']};")
        foot.addWidget(total_lbl)
        lay.addLayout(foot)

        # Action button: advance to next status
        btn_row = QHBoxLayout()
        next_status = {
            "Pending":   "Preparing",
            "Preparing": "Ready",
            "Ready":     "Completed",
        }.get(self.order.status)

        if next_status:
            btn_label = {
                "Pending":   "Start Preparing →",
                "Preparing": "Mark Ready →",
                "Ready":     "Complete →",
            }[self.order.status]
            btn = QPushButton(btn_label)
            btn.setProperty("variant", "accent" if self.order.status != "Ready" else "success")
            btn.setMinimumHeight(32)
            btn.clicked.connect(
                lambda _, o=self.order, s=next_status: self.on_action(o, s))
            btn_row.addWidget(btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setProperty("variant", "ghost")
        cancel_btn.setMinimumHeight(32)
        cancel_btn.setStyleSheet(
            f"color: {COLORS['danger']}; border-color: {COLORS['danger']};")
        cancel_btn.clicked.connect(
            lambda _, o=self.order: self.on_action(o, "Cancelled"))
        btn_row.addWidget(cancel_btn)
        lay.addLayout(btn_row)


class QueueView(QWidget):
    """Queue display — auto-refreshing grid of active orders."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self._build_ui()

        # Auto-refresh every 5 seconds
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(5000)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        # Header
        header = QHBoxLayout()
        title = QLabel("Order Queue")
        title.setProperty("role", "title")
        header.addWidget(title)
        header.addStretch()
        self.refresh_btn = QPushButton("🔄  Refresh")
        self.refresh_btn.setProperty("variant", "ghost")
        self.refresh_btn.clicked.connect(self._refresh)
        header.addWidget(self.refresh_btn)
        root.addLayout(header)

        self.summary_lbl = QLabel("Loading...")
        self.summary_lbl.setProperty("role", "muted")
        root.addWidget(self.summary_lbl)

        # Scrollable grid container
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.container = QWidget()
        self.grid = QGridLayout(self.container)
        self.grid.setSpacing(10)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.scroll.setWidget(self.container)
        root.addWidget(self.scroll, 1)

        # Initial load
        self._refresh()

    # ---- data ------------------------------------------------------
    def on_show(self):
        self._refresh()

    def _refresh(self):
        # Clear existing widgets
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w is not None:
                w.deleteLater()

        try:
            orders = get_active_orders()
        except Exception as exc:
            QMessageBox.critical(self, "Error",
                                 f"Failed to load queue:\n{exc}")
            return

        # Summary line
        counts = {"Pending": 0, "Preparing": 0, "Ready": 0}
        for o in orders:
            if o.status in counts:
                counts[o.status] += 1
        self.summary_lbl.setText(
            f"Pending: {counts['Pending']}  ·  "
            f"Preparing: {counts['Preparing']}  ·  "
            f"Ready: {counts['Ready']}")

        # Render cards in a 4-column grid
        cols = 4
        if not orders:
            empty = QLabel("📭  No active orders. New orders will appear here.")
            empty.setStyleSheet(
                f"font-size: 16px; color: {COLORS['text_light']};"
                f"padding: 60px;")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(empty, 0, 0, 1, cols)
            return

        for i, order in enumerate(orders):
            r, c = divmod(i, cols)
            card = OrderCard(order, self._on_action)
            self.grid.addWidget(card, r, c)

    def _on_action(self, order: Order, new_status: str):
        """Handle status change from a card."""
        try:
            update_order_status(order.id, new_status)
            self._refresh()
            # Refresh dashboard too (in case today's totals changed)
            self.main_window.refresh_dashboard()
        except Exception as exc:
            QMessageBox.warning(self, "Update Failed",
                                f"Could not update order status:\n{exc}")
