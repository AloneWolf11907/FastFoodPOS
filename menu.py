"""
models/menu.py
==============
MenuItem + Category dataclasses and all DB queries related to menu management.
All queries are parameterized.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from database.db_manager import get_db


@dataclass
class Category:
    id: int
    name: str
    sort_order: int


@dataclass
class MenuItem:
    id: int
    name: str
    category_id: int
    category_name: str = ""
    price: float = 0.0
    description: str = ""
    is_active: bool = True
    created_at: str = ""
    # Sales stats (populated on demand)
    sold_today: int = 0
    sold_this_month: int = 0
    sold_this_year: int = 0


# ----------------------------------------------------------------------
def get_categories() -> list[Category]:
    db = get_db()
    rows = db.query(
        "SELECT id, name, sort_order FROM categories ORDER BY sort_order, name;"
    )
    return [Category(r["id"], r["name"], r["sort_order"]) for r in rows]


def get_menu_items(category_id: Optional[int] = None,
                   active_only: bool = True) -> list[MenuItem]:
    """Return menu items, optionally filtered by category."""
    db = get_db()
    sql = """
        SELECT m.id, m.name, m.category_id, c.name AS category_name,
               m.price, m.description, m.is_active, m.created_at
        FROM menu_items m
        JOIN categories c ON c.id = m.category_id
        WHERE 1=1
    """
    params: list = []
    if active_only:
        sql += " AND m.is_active = 1"
    if category_id is not None:
        sql += " AND m.category_id = ?"
        params.append(category_id)
    sql += " ORDER BY c.sort_order, m.name;"
    rows = db.query(sql, params)
    return [MenuItem(
        id=r["id"], name=r["name"], category_id=r["category_id"],
        category_name=r["category_name"], price=r["price"],
        description=r["description"], is_active=bool(r["is_active"]),
        created_at=r["created_at"],
    ) for r in rows]


def get_menu_item(item_id: int) -> Optional[MenuItem]:
    db = get_db()
    r = db.query_one(
        """SELECT m.id, m.name, m.category_id, c.name AS category_name,
                  m.price, m.description, m.is_active, m.created_at
           FROM menu_items m
           JOIN categories c ON c.id = m.category_id
           WHERE m.id = ?;""",
        (item_id,),
    )
    if not r:
        return None
    return MenuItem(
        id=r["id"], name=r["name"], category_id=r["category_id"],
        category_name=r["category_name"], price=r["price"],
        description=r["description"], is_active=bool(r["is_active"]),
        created_at=r["created_at"],
    )


def add_menu_item(name: str, category_id: int, price: float,
                  description: str = "", is_active: bool = True) -> int:
    """Insert a new menu item; returns the new row id."""
    from datetime import datetime
    db = get_db()
    db.execute(
        """INSERT INTO menu_items
           (name, category_id, price, description, is_active, created_at)
           VALUES (?, ?, ?, ?, ?, ?);""",
        (name.strip(), category_id, float(price), description.strip(),
         1 if is_active else 0, datetime.now().isoformat()),
    )
    return db.last_insert_id()


def update_menu_item(item_id: int, name: str, category_id: int,
                     price: float, description: str, is_active: bool) -> None:
    db = get_db()
    db.execute(
        """UPDATE menu_items
           SET name=?, category_id=?, price=?, description=?, is_active=?
           WHERE id=?;""",
        (name.strip(), category_id, float(price), description.strip(),
         1 if is_active else 0, item_id),
    )


def delete_menu_item(item_id: int) -> None:
    """Soft-delete by setting is_active=0 (preserves order history FK)."""
    db = get_db()
    db.execute("UPDATE menu_items SET is_active=0 WHERE id=?;", (item_id,))


def get_sales_count(item_id: int) -> dict:
    """Return {today, month, year, all_time} sold counts for a menu item."""
    db = get_db()
    today = date.today().isoformat()
    month = date.today().strftime("%Y-%m")
    year  = str(date.today().year)

    def _sum(where_clause: str, param: str | None = None) -> int:
        if param is None:
            row = db.query_one(
                f"""SELECT COALESCE(SUM(oi.quantity),0) AS n
                    FROM order_items oi
                    JOIN orders o ON o.id = oi.order_id
                    WHERE oi.menu_item_id = ? AND {where_clause};""",
                (item_id,),
            )
        else:
            row = db.query_one(
                f"""SELECT COALESCE(SUM(oi.quantity),0) AS n
                    FROM order_items oi
                    JOIN orders o ON o.id = oi.order_id
                    WHERE oi.menu_item_id = ? AND {where_clause};""",
                (item_id, param),
            )
        return int(row["n"]) if row else 0

    return {
        "today":      _sum("date(o.order_date) = ?", today),
        "this_month": _sum("strftime('%Y-%m', o.order_date) = ?", month),
        "this_year":  _sum("strftime('%Y', o.order_date) = ?", year),
        "all_time":   _sum("1=1"),
    }
