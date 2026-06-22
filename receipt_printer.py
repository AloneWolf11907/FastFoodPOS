"""
utils/receipt_printer.py
========================
Receipt printing for Mujahid Foods POS.

Two output modes:
  1) THERMAL  — 80mm roll. Renders an HTML document at ~576px width,
     prints via QPrinter with a small page rect. Suitable for Epson /
     Star / Xprinter thermal printers.
  2) STANDARD — A4 portrait. Renders the same content but on a normal
     page size for laser / inkjet printers.

Both modes build the receipt body as HTML so the visual layout is
consistent, then hand it to QTextDocument for rendering.

All errors are caught and surfaced to the caller (never crash the app
on a printer failure — show a dialog and offer "save as PDF" fallback).
"""
from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QSizeF
from PyQt6.QtGui import QTextDocument
from PyQt6.QtPrintSupport import QPrinter, QPrintDialog
from PyQt6.QtWidgets import QApplication, QWidget, QMessageBox

from config import (RECEIPT_PAPER_WIDTH_PX, RESTAURANT_ADDRESS,
                    RESTAURANT_EMAIL, RESTAURANT_NAME, RESTAURANT_PHONE,
                    RESTAURANT_TAGLINE)
from models.order import Order
from utils.helpers import format_money, format_money_plain, format_datetime


# ----------------------------------------------------------------------
# HTML builder
# ----------------------------------------------------------------------
def _build_receipt_html(order: Order, settings: dict) -> str:
    """Build the HTML body for a receipt.

    `settings` is a dict of restaurant info (name, address, phone, etc.)
    pulled from the DB so the user can change them in Settings.
    """
    name    = settings.get("restaurant_name", RESTAURANT_NAME)
    tagline = settings.get("restaurant_tagline", RESTAURANT_TAGLINE)
    address = settings.get("restaurant_address", RESTAURANT_ADDRESS)
    phone   = settings.get("restaurant_phone", RESTAURANT_PHONE)
    thanks  = settings.get("thank_you_message",
                            "Thank you for dining at Mujahid Foods!")

    # Items rows
    rows_html = ""
    for it in order.items:
        rows_html += f"""
        <tr>
            <td class="qty">{it.quantity}x</td>
            <td class="name">{_esc(it.name)}</td>
            <td class="amt">{format_money_plain(it.line_total)}</td>
        </tr>"""

    tax_row = ""
    if order.tax_amount > 0:
        tax_row = f"""
        <tr>
            <td colspan="2" class="lbl">Tax ({order.tax_rate:.2f}%)</td>
            <td class="amt">{format_money_plain(order.tax_amount)}</td>
        </tr>"""

    return f"""
    <html><head><style>
        body {{
            font-family: 'Courier New', monospace;
            font-size: 11px;
            color: #000;
            margin: 0; padding: 4px;
            width: {RECEIPT_PAPER_WIDTH_PX}px;
        }}
        .center {{ text-align: center; }}
        .header .name {{
            font-size: 18px; font-weight: bold;
            margin: 4px 0 0 0;
        }}
        .header .tagline {{ font-style: italic; margin: 2px 0; }}
        .header .meta   {{ font-size: 10px; margin: 1px 0; }}
        .sep {{
            border-top: 1px dashed #000;
            margin: 6px 0;
        }}
        table {{ width: 100%; border-collapse: collapse; }}
        td.qty  {{ width: 36px; text-align: left; }}
        td.name {{ text-align: left; }}
        td.amt  {{ text-align: right; }}
        .lbl {{ text-align: left; }}
        .total-row td {{ font-weight: bold; font-size: 13px;
                         border-top: 1px solid #000; padding-top: 4px; }}
        .queue-box {{
            border: 2px solid #000;
            padding: 6px;
            margin: 6px 0;
            text-align: center;
        }}
        .queue-box .lbl {{ font-size: 10px; }}
        .queue-box .num {{ font-size: 28px; font-weight: bold; }}
        .footer {{ margin-top: 6px; }}
    </style></head><body>

        <div class="header center">
            <div class="name">{_esc(name)}</div>
            <div class="tagline">{_esc(tagline)}</div>
            <div class="meta">{_esc(address)}</div>
            <div class="meta">Tel: {_esc(phone)}</div>
        </div>

        <div class="sep"></div>

        <table>
            <tr>
                <td class="lbl" colspan="2">Queue #: <b>{order.queue_number}</b></td>
                <td class="amt">{_esc(order.order_date.split('T')[0])}</td>
            </tr>
            <tr>
                <td class="lbl" colspan="2">Order #: {order.id}</td>
                <td class="amt">{_esc(order.order_date.split('T')[1][:8] if 'T' in order.order_date else '')}</td>
            </tr>
            <tr>
                <td class="lbl" colspan="3">Payment: {_esc(order.payment_method)}</td>
            </tr>
        </table>

        <div class="sep"></div>

        <table>
            <thead>
                <tr>
                    <th class="qty" style="text-align:left;">Qty</th>
                    <th class="name" style="text-align:left;">Item</th>
                    <th class="amt" style="text-align:right;">Amount</th>
                </tr>
            </thead>
            <tbody>
                {rows_html}
            </tbody>
        </table>

        <div class="sep"></div>

        <table>
            <tr>
                <td class="lbl" colspan="2">Subtotal</td>
                <td class="amt">{format_money_plain(order.subtotal)}</td>
            </tr>
            {tax_row}
            <tr class="total-row">
                <td class="lbl" colspan="2">TOTAL</td>
                <td class="amt">{format_money_plain(order.total)}</td>
            </tr>
        </table>

        <div class="queue-box">
            <div class="lbl">YOUR QUEUE NUMBER</div>
            <div class="num">{order.queue_number}</div>
        </div>

        <div class="footer center">
            <div>{_esc(thanks)}</div>
            <div style="font-size:10px; margin-top:4px;">
                {_esc(RESTAURANT_EMAIL)}
            </div>
            <div style="font-size:10px;">
                Printed: {_esc(format_datetime(order.order_date))}
            </div>
        </div>

    </body></html>
    """


def _esc(text: str) -> str:
    """Minimal HTML escaping."""
    if text is None:
        return ""
    return (str(text).replace("&", "&amp;")
                     .replace("<", "&lt;")
                     .replace(">", "&gt;"))


# ----------------------------------------------------------------------
# Public printing API
# ----------------------------------------------------------------------
def _get_settings() -> dict:
    """Fetch restaurant settings from DB for the receipt header."""
    from database.db_manager import get_db
    db = get_db()
    return {
        "restaurant_name":    db.get_setting("restaurant_name", RESTAURANT_NAME),
        "restaurant_tagline": db.get_setting("restaurant_tagline", RESTAURANT_TAGLINE),
        "restaurant_address": db.get_setting("restaurant_address", RESTAURANT_ADDRESS),
        "restaurant_phone":   db.get_setting("restaurant_phone", RESTAURANT_PHONE),
        "thank_you_message":  db.get_setting("thank_you_message",
                                              "Thank you for dining at Mujahid Foods!"),
    }


def print_receipt(order: Order,
                  thermal: bool = True,
                  parent: Optional[QWidget] = None) -> bool:
    """
    Print a receipt for the given order.

    Parameters
    ----------
    order : Order
    thermal : bool
        True  -> 80mm thermal printer (default).
        False -> standard A4 printer.
    parent : optional QWidget for dialog parenting.

    Returns True if the print job was accepted, False otherwise.
    Never raises — printer errors are caught and shown via QMessageBox.
    """
    try:
        settings = _get_settings()
        html = _build_receipt_html(order, settings)

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        if thermal:
            # 80mm roll: ~80mm x 297mm page; printer will roll-feed.
            printer.setPageSize(QPrinter.PageSize.Custom)
            printer.setPaperSize(QSizeF(80, 297), QPrinter.Unit.Millimeter)
            printer.setPageMargins(2, 2, 2, 2, QPrinter.Unit.Millimeter)
        else:
            printer.setPageSize(QPrinter.PageSize.A4)
            printer.setPageMargins(10, 10, 10, 10, QPrinter.Unit.Millimeter)

        # Show the print dialog so the user can pick the thermal printer
        dialog = QPrintDialog(printer, parent)
        dialog.setWindowTitle("Print Receipt")
        if dialog.exec() != QPrintDialog.DialogCode.Accepted:
            return False

        # Render HTML -> printer
        doc = QTextDocument()
        doc.setHtml(html)
        doc.print_(printer)
        return True

    except Exception as exc:
        QMessageBox.critical(
            parent, "Print Error",
            f"Failed to print receipt:\n{exc}\n\n"
            "Check that a printer is installed and try again."
        )
        return False


def print_receipt_silent(order: Order,
                         thermal: bool = True,
                         parent: Optional[QWidget] = None) -> bool:
    """
    Print directly to the system default printer without showing a dialog.
    Useful for one-click print after order confirmation.
    Falls back to print_receipt() (with dialog) on any error.
    """
    try:
        settings = _get_settings()
        html = _build_receipt_html(order, settings)

        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        if thermal:
            printer.setPageSize(QPrinter.PageSize.Custom)
            printer.setPaperSize(QSizeF(80, 297), QPrinter.Unit.Millimeter)
            printer.setPageMargins(2, 2, 2, 2, QPrinter.Unit.Millimeter)
        else:
            printer.setPageSize(QPrinter.PageSize.A4)
            printer.setPageMargins(10, 10, 10, 10, QPrinter.Unit.Millimeter)

        doc = QTextDocument()
        doc.setHtml(html)
        doc.print_(printer)
        return True
    except Exception as exc:
        # Fall back to dialog-based printing
        return print_receipt(order, thermal=thermal, parent=parent)


def preview_receipt_html(order: Order) -> str:
    """Return the receipt HTML — useful for in-app preview widgets."""
    return _build_receipt_html(order, _get_settings())
