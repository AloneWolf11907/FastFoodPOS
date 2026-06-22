"""
ui/reports_view.py
==================
Sales & financial reports.

Three tabs:
  1) Daily  — pick a date → KPIs + orders table + P&L input (COGS) + export PDF/CSV
  2) Monthly — pick year + month → KPIs + day-by-day breakdown table + export
  3) Yearly — pick year → KPIs + month-by-month breakdown table + export

P&L: user enters the day's cost-of-goods-sold → app computes net profit/loss.
All exports are saved to /home/z/my-project/mujahid_pos/exports/.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QFrame, QTabWidget, QTableWidget,
                              QTableWidgetItem, QHeaderView, QMessageBox,
                              QDateEdit, QSpinBox, QFormLayout, QLineEdit,
                              QFileDialog, QGridLayout, QInputDialog)

from config import EXPORT_DIR, COLORS
from models.order import (get_sales_summary, get_orders_by_date_range,
                          get_daily_breakdown, get_monthly_breakdown,
                          get_top_products, set_daily_cogs, get_daily_cogs,
                          get_today_orders, get_order)
from utils.helpers import format_money, format_date, format_datetime
from utils.pdf_export import (export_daily_report_pdf,
                              export_monthly_report_pdf,
                              export_yearly_report_pdf,
                              export_orders_csv,
                              export_breakdown_csv)


# ======================================================================
# Helper: build a KPI strip
# ======================================================================
def kpi_strip(items: list[tuple[str, str]]) -> QWidget:
    """Return a horizontal strip of KPI mini-cards."""
    w = QWidget()
    lay = QGridLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)
    for i, (label, value) in enumerate(items):
        card = QFrame()
        card.setProperty("variant", "kpi")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(10, 8, 10, 8)
        cl.setSpacing(2)
        l1 = QLabel(label.upper())
        l1.setProperty("role", "kpi-label")
        l2 = QLabel(value)
        l2.setProperty("role", "kpi-value")
        l2.setStyleSheet(
            f"font-size: 20px; font-weight: 700; color: {COLORS['primary']};")
        cl.addWidget(l1)
        cl.addWidget(l2)
        lay.addWidget(card, 0, i)
    return w


# ======================================================================
# Daily report tab
# ======================================================================
class DailyReportTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Date picker + refresh
        top = QHBoxLayout()
        top.addWidget(QLabel("Date:"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(date.today())
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.dateChanged.connect(self._refresh)
        top.addWidget(self.date_edit)
        top.addStretch()
        self.refresh_btn = QPushButton("🔄  Refresh")
        self.refresh_btn.setProperty("variant", "ghost")
        self.refresh_btn.clicked.connect(self._refresh)
        top.addWidget(self.refresh_btn)
        root.addLayout(top)

        # KPI strip
        self.kpi_holder = QVBoxLayout()
        root.addLayout(self.kpi_holder)

        # P&L input
        pnl_frame = QFrame()
        pnl_frame.setProperty("variant", "card")
        pl = QFormLayout(pnl_frame)
        pl.setContentsMargins(12, 10, 12, 10)
        self.cogs_edit = QLineEdit()
        self.cogs_edit.setPlaceholderText("e.g. 5000")
        pl.addRow("Cost of Goods Sold (Rs.):", self.cogs_edit)
        self.pnl_notes_edit = QLineEdit()
        self.pnl_notes_edit.setPlaceholderText("Optional notes...")
        pl.addRow("Notes:", self.pnl_notes_edit)
        save_pnl_btn = QPushButton("Save COGS & Calculate P&L")
        save_pnl_btn.setProperty("variant", "accent")
        save_pnl_btn.clicked.connect(self._save_cogs)
        pl.addRow(save_pnl_btn)
        root.addWidget(pnl_frame)

        # Orders table
        lbl = QLabel("Orders")
        lbl.setProperty("role", "subtitle")
        root.addWidget(lbl)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Order #", "Queue", "Time", "Items", "Total", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.table, 1)

        # Export buttons
        export_row = QHBoxLayout()
        export_row.addStretch()
        self.pdf_btn = QPushButton("📄  Export PDF")
        self.pdf_btn.clicked.connect(self._export_pdf)
        export_row.addWidget(self.pdf_btn)
        self.csv_btn = QPushButton("📊  Export CSV")
        self.csv_btn.setProperty("variant", "accent")
        self.csv_btn.clicked.connect(self._export_csv)
        export_row.addWidget(self.csv_btn)
        root.addLayout(export_row)

    def _refresh(self):
        qd = self.date_edit.date()
        d = date(qd.year(), qd.month(), qd.day())
        self._current_date = d
        self._summary = get_sales_summary(d)
        orders = list(get_orders_by_date_range(d, d))
        # Fetch items for each order (needed for the "Items" count)
        for o in orders:
            full = get_order(o.id, with_items=True)
            if full:
                o.items = full.items
        self._orders = orders

        # KPI strip (clear + rebuild)
        while self.kpi_holder.count():
            w = self.kpi_holder.takeAt(0).widget()
            if w:
                w.deleteLater()
        cogs_data = get_daily_cogs(d)
        cogs_val = cogs_data["total_cogs"] if cogs_data else 0
        net = self._summary["total"] - cogs_val
        self.kpi_holder.addWidget(kpi_strip([
            ("Total Revenue",    format_money(self._summary["total"])),
            ("Orders",           str(self._summary["order_count"])),
            ("Items Sold",       str(self._summary["items_sold"])),
            ("Cost of Goods",    format_money(cogs_val)),
            ("Net Profit/Loss",  format_money(net)),
        ]))

        # Pre-fill COGS input if set
        if cogs_data:
            self.cogs_edit.setText(str(int(cogs_data["total_cogs"])))
            self.pnl_notes_edit.setText(cogs_data.get("notes", ""))
        else:
            self.cogs_edit.clear()
            self.pnl_notes_edit.clear()

        # Orders table
        self.table.setRowCount(len(orders))
        for i, o in enumerate(orders):
            self.table.setItem(i, 0, QTableWidgetItem(str(o.id)))
            self.table.setItem(i, 1, QTableWidgetItem(str(o.queue_number)))
            time_str = (o.order_date.split("T")[1][:8]
                        if "T" in o.order_date else "")
            self.table.setItem(i, 2, QTableWidgetItem(time_str))
            self.table.setItem(i, 3, QTableWidgetItem(str(len(o.items))))
            self.table.setItem(i, 4, QTableWidgetItem(format_money(o.total)))
            self.table.setItem(i, 5, QTableWidgetItem(o.status))

    def _save_cogs(self):
        from utils.helpers import is_valid_price
        cogs_str = self.cogs_edit.text().strip()
        if not is_valid_price(cogs_str):
            QMessageBox.warning(self, "Invalid Input",
                                "COGS must be a non-negative number.")
            return
        try:
            cogs = float(cogs_str)
            notes = self.pnl_notes_edit.text().strip()
            set_daily_cogs(self._current_date, cogs, notes)
            QMessageBox.information(self, "Saved",
                                    "COGS saved. P&L recalculated.")
            self._refresh()
        except Exception as exc:
            QMessageBox.critical(self, "Save Failed", str(exc))

    def _export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save PDF",
            str(EXPORT_DIR / f"daily_report_{self._current_date.isoformat()}.pdf"),
            "PDF Files (*.pdf)")
        if not path:
            return
        try:
            # Re-fetch orders with items for the report
            orders_with_items = []
            for o in self._orders:
                full = get_order(o.id, with_items=True)
                if full:
                    orders_with_items.append(full)
            summary_with_cogs = dict(self._summary)
            cogs_data = get_daily_cogs(self._current_date)
            if cogs_data:
                summary_with_cogs["cogs"] = cogs_data["total_cogs"]
            export_daily_report_pdf(self._current_date, summary_with_cogs,
                                     orders_with_items, path)
            QMessageBox.information(self, "Exported", f"PDF saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save CSV",
            str(EXPORT_DIR / f"daily_orders_{self._current_date.isoformat()}.csv"),
            "CSV Files (*.csv)")
        if not path:
            return
        try:
            export_orders_csv(self._orders, path)
            QMessageBox.information(self, "Exported", f"CSV saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))


# ======================================================================
# Monthly report tab
# ======================================================================
class MonthlyReportTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        top = QHBoxLayout()
        top.addWidget(QLabel("Year:"))
        self.year_spin = QSpinBox()
        self.year_spin.setRange(2020, 2100)
        self.year_spin.setValue(date.today().year)
        self.year_spin.valueChanged.connect(self._refresh)
        top.addWidget(self.year_spin)
        top.addWidget(QLabel("Month:"))
        self.month_spin = QSpinBox()
        self.month_spin.setRange(1, 12)
        self.month_spin.setValue(date.today().month)
        self.month_spin.valueChanged.connect(self._refresh)
        top.addWidget(self.month_spin)
        top.addStretch()
        root.addLayout(top)

        # KPI holder
        self.kpi_holder = QVBoxLayout()
        root.addLayout(self.kpi_holder)

        # Breakdown table
        lbl = QLabel("Day-by-Day Breakdown")
        lbl.setProperty("role", "subtitle")
        root.addWidget(lbl)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Date", "Orders", "Revenue"])
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.table, 1)

        # Export
        export_row = QHBoxLayout()
        export_row.addStretch()
        self.pdf_btn = QPushButton("📄  Export PDF")
        self.pdf_btn.clicked.connect(self._export_pdf)
        export_row.addWidget(self.pdf_btn)
        self.csv_btn = QPushButton("📊  Export CSV")
        self.csv_btn.setProperty("variant", "accent")
        self.csv_btn.clicked.connect(self._export_csv)
        export_row.addWidget(self.csv_btn)
        root.addLayout(export_row)

    def _refresh(self):
        year = self.year_spin.value()
        month = self.month_spin.value()
        self._year = year
        self._month = month
        self._breakdown = get_daily_breakdown(year, month)

        # Aggregate
        total_orders = sum(r["order_count"] for r in self._breakdown)
        total_rev = sum(r["total"] for r in self._breakdown)
        self._summary = {
            "order_count": total_orders,
            "total": total_rev,
            "subtotal": sum(r["subtotal"] for r in self._breakdown),
            "tax": 0.0,
            "items_sold": 0,  # not aggregated at month level
        }

        # KPI
        while self.kpi_holder.count():
            w = self.kpi_holder.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.kpi_holder.addWidget(kpi_strip([
            ("Total Revenue", format_money(total_rev)),
            ("Total Orders",  str(total_orders)),
            ("Active Days",   str(len(self._breakdown))),
            ("Avg Daily Rev", format_money(
                total_rev / len(self._breakdown) if self._breakdown else 0)),
        ]))

        # Table
        self.table.setRowCount(len(self._breakdown))
        for i, r in enumerate(self._breakdown):
            self.table.setItem(i, 0, QTableWidgetItem(format_date(r["date"])))
            self.table.setItem(i, 1, QTableWidgetItem(str(r["order_count"])))
            self.table.setItem(i, 2, QTableWidgetItem(format_money(r["total"])))
        # Total row
        total_row = len(self._breakdown)
        self.table.setRowCount(total_row + 1)
        self.table.setItem(total_row, 0, QTableWidgetItem("TOTAL"))
        self.table.setItem(total_row, 1, QTableWidgetItem(str(total_orders)))
        self.table.setItem(total_row, 2, QTableWidgetItem(format_money(total_rev)))
        for c in range(3):
            item = self.table.item(total_row, c)
            item.setForeground(Qt.GlobalColor.white)
            f = item.font()
            f.setBold(True)
            item.setFont(f)
            item.setBackground(Qt.GlobalColor.darkRed)

    def _export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save PDF",
            str(EXPORT_DIR / f"monthly_{self._year}-{self._month:02d}.pdf"),
            "PDF Files (*.pdf)")
        if not path:
            return
        try:
            export_monthly_report_pdf(self._year, self._month,
                                       self._breakdown, self._summary, path)
            QMessageBox.information(self, "Exported", f"PDF saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save CSV",
            str(EXPORT_DIR / f"monthly_{self._year}-{self._month:02d}.csv"),
            "CSV Files (*.csv)")
        if not path:
            return
        try:
            export_breakdown_csv(
                self._breakdown,
                [("Date", "date"), ("Orders", "order_count"),
                 ("Revenue", "total")],
                path)
            QMessageBox.information(self, "Exported", f"CSV saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))


# ======================================================================
# Yearly report tab
# ======================================================================
class YearlyReportTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        top = QHBoxLayout()
        top.addWidget(QLabel("Year:"))
        self.year_spin = QSpinBox()
        self.year_spin.setRange(2020, 2100)
        self.year_spin.setValue(date.today().year)
        self.year_spin.valueChanged.connect(self._refresh)
        top.addWidget(self.year_spin)
        top.addStretch()
        root.addLayout(top)

        self.kpi_holder = QVBoxLayout()
        root.addLayout(self.kpi_holder)

        lbl = QLabel("Month-by-Month Breakdown")
        lbl.setProperty("role", "subtitle")
        root.addWidget(lbl)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Month", "Orders", "Revenue"])
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.table, 1)

        export_row = QHBoxLayout()
        export_row.addStretch()
        self.pdf_btn = QPushButton("📄  Export PDF")
        self.pdf_btn.clicked.connect(self._export_pdf)
        export_row.addWidget(self.pdf_btn)
        self.csv_btn = QPushButton("📊  Export CSV")
        self.csv_btn.setProperty("variant", "accent")
        self.csv_btn.clicked.connect(self._export_csv)
        export_row.addWidget(self.csv_btn)
        root.addLayout(export_row)

    def _refresh(self):
        year = self.year_spin.value()
        self._year = year
        self._breakdown = get_monthly_breakdown(year)

        total_orders = sum(r["order_count"] for r in self._breakdown)
        total_rev = sum(r["total"] for r in self._breakdown)
        self._summary = {
            "order_count": total_orders,
            "total": total_rev,
            "subtotal": sum(r["subtotal"] for r in self._breakdown),
            "tax": 0.0, "items_sold": 0,
        }

        while self.kpi_holder.count():
            w = self.kpi_holder.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.kpi_holder.addWidget(kpi_strip([
            ("Total Revenue",  format_money(total_rev)),
            ("Total Orders",   str(total_orders)),
            ("Active Months",  str(len(self._breakdown))),
            ("Avg Monthly Rev",format_money(
                total_rev / len(self._breakdown) if self._breakdown else 0)),
        ]))

        # Build all 12 months even if no sales (show 0)
        month_names = ["January", "February", "March", "April", "May",
                       "June", "July", "August", "September", "October",
                       "November", "December"]
        by_month = {r["month"]: r for r in self._breakdown}
        rows = []
        for m in range(1, 13):
            r = by_month.get(m)
            rows.append({
                "month_name": month_names[m - 1],
                "order_count": r["order_count"] if r else 0,
                "total": r["total"] if r else 0.0,
            })

        self.table.setRowCount(12)
        for i, r in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(r["month_name"]))
            self.table.setItem(i, 1, QTableWidgetItem(str(r["order_count"])))
            self.table.setItem(i, 2, QTableWidgetItem(format_money(r["total"])))
        # Total row
        self.table.setRowCount(13)
        self.table.setItem(12, 0, QTableWidgetItem("TOTAL"))
        self.table.setItem(12, 1, QTableWidgetItem(str(total_orders)))
        self.table.setItem(12, 2, QTableWidgetItem(format_money(total_rev)))
        for c in range(3):
            item = self.table.item(12, c)
            item.setForeground(Qt.GlobalColor.white)
            f = item.font()
            f.setBold(True)
            item.setFont(f)
            item.setBackground(Qt.GlobalColor.darkRed)

        self._rows_for_export = rows

    def _export_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save PDF",
            str(EXPORT_DIR / f"yearly_{self._year}.pdf"),
            "PDF Files (*.pdf)")
        if not path:
            return
        try:
            # Adapt breakdown to format expected by export fn
            adapted = [{
                "month": i + 1,
                "order_count": r["order_count"],
                "total": r["total"],
                "subtotal": r["total"],
            } for i, r in enumerate(self._rows_for_export)]
            export_yearly_report_pdf(self._year, adapted,
                                      self._summary, path)
            QMessageBox.information(self, "Exported", f"PDF saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save CSV",
            str(EXPORT_DIR / f"yearly_{self._year}.csv"),
            "CSV Files (*.csv)")
        if not path:
            return
        try:
            export_breakdown_csv(
                self._rows_for_export,
                [("Month", "month_name"), ("Orders", "order_count"),
                 ("Revenue", "total")],
                path)
            QMessageBox.information(self, "Exported", f"CSV saved to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Failed", str(exc))


# ======================================================================
# Reports view (tabbed)
# ======================================================================
class ReportsView(QWidget):
    """Reports screen (admin only)."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(12)

        title = QLabel("Sales Reports")
        title.setProperty("role", "title")
        root.addWidget(title)

        self.tabs = QTabWidget()
        self.daily_tab = DailyReportTab()
        self.monthly_tab = MonthlyReportTab()
        self.yearly_tab = YearlyReportTab()
        self.tabs.addTab(self.daily_tab,   "Daily")
        self.tabs.addTab(self.monthly_tab, "Monthly")
        self.tabs.addTab(self.yearly_tab,  "Yearly")
        root.addWidget(self.tabs, 1)

    def on_show(self):
        # Refresh the visible tab when the user navigates here
        try:
            self.daily_tab._refresh()
            self.monthly_tab._refresh()
            self.yearly_tab._refresh()
        except Exception:
            pass
