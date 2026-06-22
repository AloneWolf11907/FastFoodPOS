"""
ui/dashboard_view.py
====================
Home dashboard.

Shows:
  - KPI cards: today's revenue, today's orders, items sold, average order value
  - P&L summary card (today's revenue minus today's COGS, if set)
  - Top-selling products table (today)
  - 7-day sales trend line chart (PyQt6-Charts)
  - Quick action button: "New Order"

Refreshes every time the view is shown (on_show).
"""
from __future__ import annotations

from datetime import date

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QFrame, QGridLayout, QTableWidget,
                              QTableWidgetItem, QHeaderView, QSizePolicy)

from config import COLORS
from models.order import (get_sales_summary, get_top_products,
                          get_sales_trend, get_daily_cogs)
from utils.helpers import format_money, format_date


# Optional chart import — the app still works if PyQt6-Charts is missing.
try:
    from PyQt6.QtCharts import (QChart, QChartView, QLineSeries,
                                QBarSeries, QBarSet, QBarCategoryAxis,
                                QValueAxis)
    from PyQt6.QtGui import QPainter
    HAS_CHARTS = True
except ImportError:
    HAS_CHARTS = False


class KPICard(QFrame):
    """Small card: label (top) + big value (bottom)."""

    def __init__(self, label: str, value: str, variant: str = "kpi"):
        super().__init__()
        self.setProperty("variant", variant)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)

        self.label_label = QLabel(label.upper())
        self.label_label.setProperty("role", "kpi-label")

        self.value_label = QLabel(value)
        self.value_label.setProperty("role", "kpi-value")

        lay.addWidget(self.label_label)
        lay.addWidget(self.value_label)

    def set_value(self, value: str):
        self.value_label.setText(value)


class DashboardView(QWidget):
    """The home dashboard."""

    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        # Header row
        header = QHBoxLayout()
        title = QLabel("Dashboard")
        title.setProperty("role", "title")
        header.addWidget(title)
        header.addStretch()
        self.new_order_btn = QPushButton("🧾  New Order")
        self.new_order_btn.setProperty("variant", "accent")
        self.new_order_btn.setMinimumWidth(140)
        self.new_order_btn.clicked.connect(self._go_to_order)
        header.addWidget(self.new_order_btn)
        root.addLayout(header)

        today_label = QLabel(f"Today · {format_date(date.today())}")
        today_label.setProperty("role", "muted")
        root.addWidget(today_label)

        # KPI row
        kpi_row = QGridLayout()
        kpi_row.setSpacing(12)
        self.kpi_revenue  = KPICard("Today's Revenue", "—", "kpi")
        self.kpi_orders   = KPICard("Orders Today", "—", "kpi-accent")
        self.kpi_items    = KPICard("Items Sold", "—", "kpi")
        self.kpi_avg      = KPICard("Avg Order Value", "—", "kpi-accent")
        kpi_row.addWidget(self.kpi_revenue, 0, 0)
        kpi_row.addWidget(self.kpi_orders,  0, 1)
        kpi_row.addWidget(self.kpi_items,   0, 2)
        kpi_row.addWidget(self.kpi_avg,     0, 3)
        root.addLayout(kpi_row)

        # P&L row
        pnl_row = QHBoxLayout()
        pnl_row.setSpacing(12)
        self.pnl_card = KPICard("Net Profit / Loss (Today)", "—",
                                "kpi-success")
        self.cogs_card = KPICard("Cost of Goods (Today)", "—", "kpi")
        pnl_row.addWidget(self.pnl_card)
        pnl_row.addWidget(self.cogs_card)
        pnl_row.addStretch()
        root.addLayout(pnl_row)

        # Charts + Top products
        body_row = QHBoxLayout()
        body_row.setSpacing(12)

        # Trend chart
        chart_frame = QFrame()
        chart_frame.setProperty("variant", "card")
        cl = QVBoxLayout(chart_frame)
        cl.setContentsMargins(12, 12, 12, 12)
        cl.setSpacing(8)
        ct = QLabel("7-Day Sales Trend")
        ct.setProperty("role", "subtitle")
        cl.addWidget(ct)
        if HAS_CHARTS:
            self.chart_view = QChartView()
            self.chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.chart_view.setMinimumHeight(280)
            cl.addWidget(self.chart_view)
        else:
            warn = QLabel("PyQt6-Charts not installed — chart disabled.\n"
                          "Run: pip install PyQt6-Charts")
            warn.setProperty("role", "muted")
            cl.addWidget(warn)
        body_row.addWidget(chart_frame, 3)

        # Top products
        top_frame = QFrame()
        top_frame.setProperty("variant", "card")
        tl = QVBoxLayout(top_frame)
        tl.setContentsMargins(12, 12, 12, 12)
        tl.setSpacing(8)
        tt = QLabel("Top Products (Today)")
        tt.setProperty("role", "subtitle")
        tl.addWidget(tt)

        self.top_table = QTableWidget(0, 3)
        self.top_table.setHorizontalHeaderLabels(["Product", "Qty", "Revenue"])
        self.top_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        self.top_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents)
        self.top_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents)
        self.top_table.verticalHeader().setVisible(False)
        self.top_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.top_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows)
        self.top_table.setMinimumHeight(280)
        tl.addWidget(self.top_table)
        body_row.addWidget(top_frame, 2)

        root.addLayout(body_row, 1)

        # Push everything up
        root.addStretch(0)

    # ---- data load -------------------------------------------------
    def on_show(self):
        """Refresh all KPIs + chart + top products."""
        today = date.today()
        summary = get_sales_summary(today)
        trend = get_sales_trend(days=7)
        top = get_top_products(day=today, limit=5)

        # KPIs
        self.kpi_revenue.set_value(format_money(summary["total"]))
        self.kpi_orders.set_value(str(summary["order_count"]))
        self.kpi_items.set_value(str(summary["items_sold"]))
        avg = (summary["total"] / summary["order_count"]
               if summary["order_count"] else 0)
        self.kpi_avg.set_value(format_money(avg))

        # P&L
        cogs_data = get_daily_cogs(today)
        if cogs_data:
            cogs = cogs_data["total_cogs"]
            net = summary["total"] - cogs
            self.cogs_card.set_value(format_money(cogs))
            self.pnl_card.set_value(format_money(net))
        else:
            self.cogs_card.set_value("Not set")
            self.pnl_card.set_value("Set COGS in Reports")

        # Top products
        self.top_table.setRowCount(len(top))
        for i, p in enumerate(top):
            self.top_table.setItem(i, 0, QTableWidgetItem(p["name"]))
            qty_item = QTableWidgetItem()
            qty_item.setData(Qt.ItemDataRole.DisplayRole, p["quantity"])
            qty_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.top_table.setItem(i, 1, qty_item)
            self.top_table.setItem(i, 2, QTableWidgetItem(format_money(p["revenue"])))

        # Chart
        if HAS_CHARTS:
            self._render_chart(trend)

    def _render_chart(self, trend: list[dict]):
        """Render the 7-day sales trend line chart."""
        series = QLineSeries()
        series.setName("Revenue (Rs.)")
        # Apply accent color
        from PyQt6.QtGui import QPen, QColor
        pen = QPen(QColor(COLORS["primary"]))
        pen.setWidth(3)
        series.setPen(pen)

        max_val = 0
        for i, point in enumerate(trend):
            series.append(i, point["total"])
            max_val = max(max_val, point["total"])

        chart = QChart()
        chart.addSeries(series)
        chart.setTitle("Revenue — last 7 days")
        chart.setAnimationOptions(QChart.AnimationOption.SeriesAnimations)
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)

        # X axis: day labels
        categories = [p["date"].split("-")[2] for p in trend]  # day-of-month
        axis_x = QBarCategoryAxis()
        axis_x.append(categories)
        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        series.attachAxis(axis_x)

        # Y axis: revenue
        axis_y = QValueAxis()
        axis_y.setTitleText("Revenue (Rs.)")
        axis_y.setLabelFormat("%.0f")
        axis_y.setMin(0)
        axis_y.setMax(max_val * 1.15 if max_val > 0 else 100)
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(axis_y)

        self.chart_view.setChart(chart)

    # ---- navigation ------------------------------------------------
    def _go_to_order(self):
        # Switch the main window's sidebar to the Order view.
        sidebar = self.main_window.sidebar
        for i in range(sidebar.count()):
            key = sidebar.item(i).data(Qt.ItemDataRole.UserRole)
            if key == "order":
                sidebar.setCurrentRow(i)
                break
