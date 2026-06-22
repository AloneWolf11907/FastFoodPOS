"""
utils/pdf_export.py
===================
PDF & CSV export for sales reports.

Uses ReportLab for PDF (handles table layout, multi-page, totals)
and stdlib csv for CSV exports.

Public functions:
  - export_daily_report_pdf(day, summary, orders, path)
  - export_monthly_report_pdf(year, month, breakdown, path)
  - export_yearly_report_pdf(year, monthly_breakdown, path)
  - export_orders_csv(orders, path)
  - export_breakdown_csv(rows, columns, path)
"""
from __future__ import annotations

import csv
from datetime import date
from typing import Iterable

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle)

from config import (COLORS, RESTAURANT_ADDRESS, RESTAURANT_NAME,
                    RESTAURANT_PHONE)
from utils.helpers import format_money, format_date, format_datetime


# ----------------------------------------------------------------------
# Shared styles
# ----------------------------------------------------------------------
def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle(
        name="RestoTitle", parent=ss["Title"],
        fontName="Helvetica-Bold", fontSize=18,
        textColor=colors.HexColor(COLORS["primary"]),
        spaceAfter=4, alignment=1,
    ))
    ss.add(ParagraphStyle(
        name="RestoSub", parent=ss["Normal"],
        fontName="Helvetica", fontSize=9, alignment=1,
        textColor=colors.HexColor("#555555"), spaceAfter=12,
    ))
    ss.add(ParagraphStyle(
        name="SectionH", parent=ss["Heading2"],
        fontName="Helvetica-Bold", fontSize=12,
        textColor=colors.HexColor(COLORS["primary_dark"]),
        spaceBefore=8, spaceAfter=4,
    ))
    return ss


def _header_footer(canvas, doc):
    """Draw restaurant name header + page number footer on every page."""
    canvas.saveState()
    # Header
    canvas.setFillColor(colors.HexColor(COLORS["primary"]))
    canvas.rect(0, A4[1] - 12 * mm, A4[0], 12 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 10)
    canvas.drawString(15 * mm, A4[1] - 8 * mm, RESTAURANT_NAME)
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(A4[0] - 15 * mm, A4[1] - 8 * mm,
                           f"{RESTAURANT_ADDRESS}  ·  Tel: {RESTAURANT_PHONE}")
    # Footer
    canvas.setFillColor(colors.HexColor("#888888"))
    canvas.setFont("Helvetica", 8)
    canvas.drawCentredString(A4[0] / 2, 8 * mm,
                             f"Page {doc.page}  ·  Generated {date.today().isoformat()}")
    canvas.restoreState()


def _new_doc(path: str) -> SimpleDocTemplate:
    return SimpleDocTemplate(
        path, pagesize=A4,
        leftMargin=15 * mm, rightMargin=15 * mm,
        topMargin=18 * mm, bottomMargin=15 * mm,
        title="Mujahid Foods Report",
        author=RESTAURANT_NAME,
    )


def _summary_table(summary: dict) -> Table:
    rows = [
        ["Metric", "Value"],
        ["Total Orders", str(summary.get("order_count", 0))],
        ["Items Sold",   str(summary.get("items_sold", 0))],
        ["Subtotal",     format_money(summary.get("subtotal", 0))],
        ["Tax",          format_money(summary.get("tax", 0))],
        ["Total Revenue", format_money(summary.get("total", 0))],
    ]
    if "cogs" in summary:
        rows.append(["Cost of Goods", format_money(summary["cogs"])])
        net = summary.get("total", 0) - summary["cogs"]
        rows.append(["Net Profit / Loss", format_money(net)])
    t = Table(rows, colWidths=[80 * mm, 60 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(COLORS["primary"])),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 10),
        ("ALIGN",      (1, 1), (1, -1), "RIGHT"),
        ("GRID",       (0, 0), (-1, -1), 0.25, colors.HexColor(COLORS["border"])),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
            [colors.white, colors.HexColor(COLORS["bg"])]),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
    ]))
    return t


# ----------------------------------------------------------------------
# Daily PDF
# ----------------------------------------------------------------------
def export_daily_report_pdf(day: date, summary: dict,
                            orders: Iterable, path: str) -> None:
    doc = _new_doc(path)
    ss = _styles()
    flow = [
        Paragraph(RESTAURANT_NAME, ss["RestoTitle"]),
        Paragraph(f"Daily Sales Report · {format_date(day)}", ss["RestoSub"]),
        Spacer(1, 6),
        Paragraph("Summary", ss["SectionH"]),
        _summary_table(summary),
        Spacer(1, 10),
        Paragraph("Orders", ss["SectionH"]),
    ]

    rows = [["#", "Queue", "Time", "Items", "Total", "Status"]]
    for i, o in enumerate(orders, start=1):
        time_str = o.order_date.split("T")[1][:5] if "T" in o.order_date else ""
        rows.append([
            str(o.id),
            str(o.queue_number),
            time_str,
            str(len(o.items)),
            format_money(o.total),
            o.status,
        ])

    tbl = Table(rows, colWidths=[14*mm, 16*mm, 18*mm, 14*mm, 28*mm, 26*mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(COLORS["accent"])),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 9),
        ("GRID",       (0, 0), (-1, -1), 0.25, colors.HexColor(COLORS["border"])),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
            [colors.white, colors.HexColor(COLORS["bg"])]),
    ]))
    flow.append(tbl)

    doc.build(flow, onFirstPage=_header_footer, onLaterPages=_header_footer)


# ----------------------------------------------------------------------
# Monthly PDF
# ----------------------------------------------------------------------
def export_monthly_report_pdf(year: int, month: int,
                              breakdown: list[dict],
                              summary: dict, path: str) -> None:
    doc = _new_doc(path)
    ss = _styles()
    month_name = date(year, month, 1).strftime("%B %Y")
    flow = [
        Paragraph(RESTAURANT_NAME, ss["RestoTitle"]),
        Paragraph(f"Monthly Sales Report · {month_name}", ss["RestoSub"]),
        Spacer(1, 6),
        Paragraph("Monthly Summary", ss["SectionH"]),
        _summary_table(summary),
        Spacer(1, 10),
        Paragraph("Day-by-Day Breakdown", ss["SectionH"]),
    ]

    rows = [["Date", "Orders", "Revenue"]]
    for r in breakdown:
        rows.append([
            format_date(r["date"]),
            str(r["order_count"]),
            format_money(r["total"]),
        ])
    rows.append(["TOTAL",
                 str(sum(r["order_count"] for r in breakdown)),
                 format_money(sum(r["total"] for r in breakdown))])

    tbl = Table(rows, colWidths=[50*mm, 35*mm, 45*mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(COLORS["accent"])),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME",   (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor(COLORS["yellow"])),
        ("FONTSIZE",   (0, 0), (-1, -1), 10),
        ("GRID",       (0, 0), (-1, -1), 0.25, colors.HexColor(COLORS["border"])),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2),
            [colors.white, colors.HexColor(COLORS["bg"])]),
    ]))
    flow.append(tbl)
    doc.build(flow, onFirstPage=_header_footer, onLaterPages=_header_footer)


# ----------------------------------------------------------------------
# Yearly PDF
# ----------------------------------------------------------------------
def export_yearly_report_pdf(year: int, breakdown: list[dict],
                             summary: dict, path: str) -> None:
    doc = _new_doc(path)
    ss = _styles()
    flow = [
        Paragraph(RESTAURANT_NAME, ss["RestoTitle"]),
        Paragraph(f"Yearly Sales Report · {year}", ss["RestoSub"]),
        Spacer(1, 6),
        Paragraph("Yearly Summary", ss["SectionH"]),
        _summary_table(summary),
        Spacer(1, 10),
        Paragraph("Month-by-Month Breakdown", ss["SectionH"]),
    ]

    rows = [["Month", "Orders", "Revenue"]]
    for r in breakdown:
        rows.append([
            date(year, r["month"], 1).strftime("%B"),
            str(r["order_count"]),
            format_money(r["total"]),
        ])
    rows.append(["TOTAL",
                 str(sum(r["order_count"] for r in breakdown)),
                 format_money(sum(r["total"] for r in breakdown))])

    tbl = Table(rows, colWidths=[50*mm, 35*mm, 45*mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(COLORS["accent"])),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME",   (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor(COLORS["yellow"])),
        ("FONTSIZE",   (0, 0), (-1, -1), 10),
        ("GRID",       (0, 0), (-1, -1), 0.25, colors.HexColor(COLORS["border"])),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2),
            [colors.white, colors.HexColor(COLORS["bg"])]),
    ]))
    flow.append(tbl)
    doc.build(flow, onFirstPage=_header_footer, onLaterPages=_header_footer)


# ----------------------------------------------------------------------
# CSV exports
# ----------------------------------------------------------------------
def export_orders_csv(orders: Iterable, path: str) -> None:
    """Export a list of Orders (with items) to CSV."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Order ID", "Queue #", "Date/Time", "Status",
                    "Payment", "Subtotal", "Tax", "Total",
                    "Item Name", "Qty", "Unit Price", "Line Total"])
        for o in orders:
            if not o.items:
                w.writerow([o.id, o.queue_number, o.order_date, o.status,
                            o.payment_method, o.subtotal, o.tax_amount,
                            o.total, "", "", "", ""])
            else:
                for it in o.items:
                    w.writerow([o.id, o.queue_number, o.order_date, o.status,
                                o.payment_method, o.subtotal, o.tax_amount,
                                o.total, it.name, it.quantity, it.price,
                                it.line_total])


def export_breakdown_csv(rows: list[dict], columns: list[tuple[str, str]],
                          path: str) -> None:
    """
    Export a generic breakdown table to CSV.

    columns: list of (header_text, dict_key)
    """
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([h for h, _ in columns])
        for r in rows:
            w.writerow([r.get(k, "") for _, k in columns])
