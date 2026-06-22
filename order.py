"""
models/order.py
===============
Order + OrderItem dataclasses and all order-related DB queries:
  - create order (transactional insert of order + items + status log)
  - get orders by day / range
  - update status
  - sales summaries (daily/monthly/yearly totals)
  - top products
  - sales trend (last 7 / 30 days)
  - daily COGS for P&L
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional

from database.db_manager import get_db


ORDER_STATUSES = ("Pending", "Preparing", "Ready", "Completed", "Cancelled")


@dataclass
class OrderItem:
    id: int
    order_id: int
    menu_item_id: Optional[int]
    name: str
    price: float
    quantity: int
    line_total: float


@dataclass
class Order:
    id: int
    queue_number: int
    order_date: str
    subtotal: float
    tax_rate: float
    tax_amount: float
    total: float
    status: str = "Pending"
    payment_method: str = "Cash"
    notes: str = ""
    items: list[OrderItem] = field(default_factory=list)


# ----------------------------------------------------------------------
def create_order(items: list[tuple[int, str, float, int]],
                 tax_rate: float = 0.0,
                 payment_method: str = "Cash",
                 notes: str = "") -> Order:
    """
    Create a new order.

    Parameters
    ----------
    items : list of (menu_item_id, name, unit_price, quantity)
    tax_rate : percentage, e.g. 5.0 for 5%
    payment_method : "Cash" | "Card" | "Mobile"
    notes : free-text note

    Returns the created Order object (with id, queue_number, items populated).
    Raises ValueError if items is empty.
    """
    if not items:
        raise ValueError("Cannot create an order with no items.")

    db = get_db()
    # Snapshot today's tax rate so historical orders keep their original tax
    queue_no = db.next_queue_number()
    now_iso = datetime.now().isoformat()
    subtotal = sum(unit_price * qty for _, _, unit_price, qty in items)
    tax_amount = round(subtotal * tax_rate / 100.0, 2)
    total = round(subtotal + tax_amount, 2)

    with db.transaction() as conn:
        cur = conn.execute(
            """INSERT INTO orders
               (queue_number, order_date, subtotal, tax_rate, tax_amount,
                total, status, payment_method, notes)
               VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?);""",
            (queue_no, now_iso, subtotal, tax_rate, tax_amount,
             total, payment_method, notes),
        )
        order_id = cur.lastrowid

        order_items: list[OrderItem] = []
        for menu_id, name, price, qty in items:
            line_total = round(price * qty, 2)
            ic = conn.execute(
                """INSERT INTO order_items
                   (order_id, menu_item_id, name_snapshot, price_snapshot,
                    quantity, line_total)
                   VALUES (?, ?, ?, ?, ?, ?);""",
                (order_id, menu_id, name, price, qty, line_total),
            )
            order_items.append(OrderItem(
                id=ic.lastrowid, order_id=order_id, menu_item_id=menu_id,
                name=name, price=price, quantity=qty, line_total=line_total,
            ))

    return Order(
        id=order_id, queue_number=queue_no, order_date=now_iso,
        subtotal=subtotal, tax_rate=tax_rate, tax_amount=tax_amount,
        total=total, status="Pending", payment_method=payment_method,
        notes=notes, items=order_items,
    )


def _row_to_order(row, with_items: bool = False) -> Order:
    order = Order(
        id=row["id"], queue_number=row["queue_number"],
        order_date=row["order_date"], subtotal=row["subtotal"],
        tax_rate=row["tax_rate"], tax_amount=row["tax_amount"],
        total=row["total"], status=row["status"],
        payment_method=row["payment_method"], notes=row["notes"] or "",
    )
    if with_items:
        db = get_db()
        rows = db.query(
            """SELECT id, order_id, menu_item_id, name_snapshot AS name,
                      price_snapshot AS price, quantity, line_total
               FROM order_items WHERE order_id=? ORDER BY id;""",
            (order.id,),
        )
        order.items = [OrderItem(
            id=r["id"], order_id=r["order_id"], menu_item_id=r["menu_item_id"],
            name=r["name"], price=r["price"], quantity=r["quantity"],
            line_total=r["line_total"],
        ) for r in rows]
    return order


def get_order(order_id: int, with_items: bool = True) -> Optional[Order]:
    db = get_db()
    row = db.query_one(
        """SELECT id, queue_number, order_date, subtotal, tax_rate,
                  tax_amount, total, status, payment_method, notes
           FROM orders WHERE id=?;""",
        (order_id,),
    )
    if not row:
        return None
    return _row_to_order(row, with_items)


def get_today_orders(status: Optional[str] = None) -> list[Order]:
    """All orders placed today (with items)."""
    db = get_db()
    today = date.today().isoformat()
    sql = """SELECT id, queue_number, order_date, subtotal, tax_rate,
                    tax_amount, total, status, payment_method, notes
             FROM orders WHERE date(order_date)=?"""
    params: list = [today]
    if status:
        sql += " AND status=?"
        params.append(status)
    sql += " ORDER BY order_date DESC;"
    return [_row_to_order(r, with_items=True) for r in db.query(sql, params)]


def get_active_orders() -> list[Order]:
    """All orders NOT completed or cancelled (for the queue display)."""
    db = get_db()
    rows = db.query(
        """SELECT id, queue_number, order_date, subtotal, tax_rate,
                  tax_amount, total, status, payment_method, notes
           FROM orders
           WHERE status IN ('Pending', 'Preparing', 'Ready')
           ORDER BY
             CASE status
               WHEN 'Ready' THEN 1
               WHEN 'Preparing' THEN 2
               WHEN 'Pending' THEN 3
             END,
             queue_number ASC;""",
    )
    return [_row_to_order(r, with_items=True) for r in rows]


def get_orders_by_date_range(start_date: date, end_date: date) -> list[Order]:
    db = get_db()
    rows = db.query(
        """SELECT id, queue_number, order_date, subtotal, tax_rate,
                  tax_amount, total, status, payment_method, notes
           FROM orders
           WHERE date(order_date) BETWEEN ? AND ?
           ORDER BY order_date DESC;""",
        (start_date.isoformat(), end_date.isoformat()),
    )
    return [_row_to_order(r, with_items=False) for r in rows]


def update_order_status(order_id: int, status: str) -> None:
    if status not in ORDER_STATUSES:
        raise ValueError(f"Invalid order status: {status}")
    db = get_db()
    db.execute("UPDATE orders SET status=? WHERE id=?;", (status, order_id))


# ----------------------------------------------------------------------
# Sales summaries
# ----------------------------------------------------------------------
def get_sales_summary(day: date) -> dict:
    """Totals for a single day."""
    db = get_db()
    row = db.query_one(
        """SELECT
             COUNT(*)                       AS order_count,
             COALESCE(SUM(subtotal),0)      AS subtotal,
             COALESCE(SUM(tax_amount),0)    AS tax,
             COALESCE(SUM(total),0)         AS total,
             COALESCE(SUM(
                (SELECT SUM(oi.quantity) FROM order_items oi
                 WHERE oi.order_id = orders.id)
             ),0)                           AS items_sold
           FROM orders
           WHERE date(order_date)=?
             AND status != 'Cancelled';""",
        (day.isoformat(),),
    )
    return {
        "date": day.isoformat(),
        "order_count": int(row["order_count"]) if row else 0,
        "subtotal": float(row["subtotal"]) if row else 0.0,
        "tax": float(row["tax"]) if row else 0.0,
        "total": float(row["total"]) if row else 0.0,
        "items_sold": int(row["items_sold"]) if row else 0,
    }


def get_daily_breakdown(year: int, month: int) -> list[dict]:
    """Day-by-day totals for one month."""
    db = get_db()
    rows = db.query(
        """SELECT date(order_date) AS d,
                  COUNT(*) AS n,
                  COALESCE(SUM(total),0) AS total,
                  COALESCE(SUM(subtotal),0) AS subtotal
           FROM orders
           WHERE status != 'Cancelled'
             AND strftime('%Y', order_date)=?
             AND strftime('%m', order_date)=?
           GROUP BY date(order_date)
           ORDER BY d;""",
        (str(year), f"{month:02d}"),
    )
    return [{
        "date": r["d"], "order_count": r["n"],
        "total": float(r["total"]), "subtotal": float(r["subtotal"]),
    } for r in rows]


def get_monthly_breakdown(year: int) -> list[dict]:
    """Month-by-month totals for one year."""
    db = get_db()
    rows = db.query(
        """SELECT strftime('%m', order_date) AS m,
                  COUNT(*) AS n,
                  COALESCE(SUM(total),0) AS total,
                  COALESCE(SUM(subtotal),0) AS subtotal
           FROM orders
           WHERE status != 'Cancelled'
             AND strftime('%Y', order_date)=?
           GROUP BY m ORDER BY m;""",
        (str(year),),
    )
    return [{
        "month": int(r["m"]), "order_count": r["n"],
        "total": float(r["total"]), "subtotal": float(r["subtotal"]),
    } for r in rows]


def get_top_products(day: Optional[date] = None, limit: int = 5) -> list[dict]:
    """Top-selling products by quantity for a given day (or all-time)."""
    db = get_db()
    if day:
        rows = db.query(
            """SELECT oi.name_snapshot AS name,
                      SUM(oi.quantity) AS qty,
                      SUM(oi.line_total) AS revenue
               FROM order_items oi
               JOIN orders o ON o.id = oi.order_id
               WHERE date(o.order_date)=? AND o.status != 'Cancelled'
               GROUP BY oi.name_snapshot
               ORDER BY qty DESC LIMIT ?;""",
            (day.isoformat(), limit),
        )
    else:
        rows = db.query(
            """SELECT oi.name_snapshot AS name,
                      SUM(oi.quantity) AS qty,
                      SUM(oi.line_total) AS revenue
               FROM order_items oi
               JOIN orders o ON o.id = oi.order_id
               WHERE o.status != 'Cancelled'
               GROUP BY oi.name_snapshot
               ORDER BY qty DESC LIMIT ?;""",
            (limit,),
        )
    return [{
        "name": r["name"], "quantity": int(r["qty"]),
        "revenue": float(r["revenue"]),
    } for r in rows]


def get_sales_trend(days: int = 7) -> list[dict]:
    """Last N days of revenue (for dashboard line chart)."""
    db = get_db()
    today = date.today()
    start = today - timedelta(days=days - 1)
    rows = db.query(
        """SELECT date(order_date) AS d,
                  COALESCE(SUM(total),0) AS total,
                  COUNT(*) AS n
           FROM orders
           WHERE status != 'Cancelled'
             AND date(order_date) BETWEEN ? AND ?
           GROUP BY date(order_date)
           ORDER BY d;""",
        (start.isoformat(), today.isoformat()),
    )
    # Build a complete date series so missing days show 0
    found = {r["d"]: r for r in rows}
    result = []
    cur = start
    while cur <= today:
        r = found.get(cur.isoformat())
        result.append({
            "date": cur.isoformat(),
            "total": float(r["total"]) if r else 0.0,
            "order_count": int(r["n"]) if r else 0,
        })
        cur += timedelta(days=1)
    return result


# ----------------------------------------------------------------------
# Profit & Loss (COGS)
# ----------------------------------------------------------------------
def set_daily_cogs(day: date, total_cogs: float, notes: str = "") -> None:
    db = get_db()
    db.execute(
        """INSERT OR REPLACE INTO daily_cogs (cogs_date, total_cogs, notes)
           VALUES (?, ?, ?);""",
        (day.isoformat(), float(total_cogs), notes.strip()),
    )


def get_daily_cogs(day: date) -> Optional[dict]:
    db = get_db()
    r = db.query_one(
        "SELECT cogs_date, total_cogs, notes FROM daily_cogs WHERE cogs_date=?;",
        (day.isoformat(),),
    )
    if not r:
        return None
    return {"date": r["cogs_date"], "total_cogs": float(r["total_cogs"]),
            "notes": r["notes"] or ""}
