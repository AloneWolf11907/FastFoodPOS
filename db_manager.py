"""
database/db_manager.py
======================
SQLite connection manager + schema initializer + seed data.

Design:
  - Single shared connection per process (thread-safe via check_same_thread=False
    and a re-entrant lock around writes).
  - Schema is created idempotently with CREATE TABLE IF NOT EXISTS.
  - On first run (empty DB), we seed:
      * Default admin user (admin / admin123) - hashed.
      * 6 categories
      * ~20 sample menu items across all categories
      * Default settings row (tax=0%, restaurant info)
  - Every public method uses parameterized queries (?-placeholders) to
    prevent SQL injection.
"""

from __future__ import annotations

import hashlib
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path
from typing import Any, Iterable, Optional

from config import (DB_PATH, DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME,
                    DEFAULT_TAX_RATE, RESTAURANT_ADDRESS, RESTAURANT_EMAIL,
                    RESTAURANT_NAME, RESTAURANT_PHONE, RESTAURANT_TAGLINE)


# ----------------------------------------------------------------------
# Password hashing (simple SHA-256 with salt).
# For a production multi-user system you'd use bcrypt/argon2 — kept simple
# here to avoid extra binary dependencies, but stored as a hash, never plain.
# ----------------------------------------------------------------------
_SALT = "mujahid_pos_salt_v1"


def hash_password(password: str) -> str:
    """Return a hex digest of salted password."""
    return hashlib.sha256(f"{_SALT}:{password}".encode("utf-8")).hexdigest()


def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash


# ----------------------------------------------------------------------
# Database manager
# ----------------------------------------------------------------------
class DatabaseManager:
    """Thread-safe SQLite manager with schema init + seed data."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = Path(db_path)
        # Ensure parent directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn: Optional[sqlite3.Connection] = None
        self._connect()
        self._init_schema()
        self._seed_if_empty()

    # ---- connection -------------------------------------------------
    def _connect(self):
        """Open a single shared connection."""
        self._conn = sqlite3.connect(
            str(self.db_path),
            check_same_thread=False,
            isolation_level="DEFERRED",  # standard sqlite3 transactional mode
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")  # better concurrency
        self._conn.execute("PRAGMA foreign_keys=ON;")

    @contextmanager
    def transaction(self):
        """Context manager wrapping a BEGIN/COMMIT/ROLLBACK block.

        Uses the sqlite3 connection's own commit/rollback methods (which
        work correctly with isolation_level='DEFERRED').
        """
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def execute(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Cursor:
        """Execute a single SQL statement with parameterized args.
        Auto-commits writes."""
        with self._lock:
            cur = self._conn.execute(sql, tuple(params))
            # Auto-commit writes (SELECT statements are no-ops on commit)
            self._conn.commit()
            return cur

    def query(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        """Run a SELECT and return all rows."""
        with self._lock:
            cur = self._conn.execute(sql, tuple(params))
            return cur.fetchall()

    def query_one(self, sql: str, params: Iterable[Any] = ()) -> Optional[sqlite3.Row]:
        with self._lock:
            cur = self._conn.execute(sql, tuple(params))
            return cur.fetchone()

    def last_insert_id(self) -> int:
        with self._lock:
            return self._conn.execute("SELECT last_insert_rowid();").fetchone()[0]

    # ---- schema -----------------------------------------------------
    def _init_schema(self):
        """Create all tables if not present."""
        with self.transaction() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                username        TEXT    NOT NULL UNIQUE,
                password_hash   TEXT    NOT NULL,
                role            TEXT    NOT NULL DEFAULT 'admin',
                created_at      TEXT    NOT NULL
            );

            CREATE TABLE IF NOT EXISTS categories (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                name            TEXT    NOT NULL UNIQUE,
                sort_order      INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS menu_items (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                name            TEXT    NOT NULL,
                category_id     INTEGER NOT NULL,
                price           REAL    NOT NULL,
                description     TEXT    DEFAULT '',
                is_active       INTEGER NOT NULL DEFAULT 1,
                created_at      TEXT    NOT NULL,
                FOREIGN KEY (category_id) REFERENCES categories(id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                queue_number    INTEGER NOT NULL,
                order_date      TEXT    NOT NULL,
                subtotal        REAL    NOT NULL,
                tax_rate        REAL    NOT NULL,
                tax_amount      REAL    NOT NULL,
                total           REAL    NOT NULL,
                status          TEXT    NOT NULL DEFAULT 'Pending',
                payment_method  TEXT    NOT NULL DEFAULT 'Cash',
                notes           TEXT    DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(order_date);
            CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
            CREATE INDEX IF NOT EXISTS idx_orders_queue ON orders(queue_number);

            CREATE TABLE IF NOT EXISTS order_items (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id        INTEGER NOT NULL,
                menu_item_id    INTEGER,
                name_snapshot   TEXT    NOT NULL,
                price_snapshot  REAL    NOT NULL,
                quantity        INTEGER NOT NULL,
                line_total      REAL    NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (menu_item_id) REFERENCES menu_items(id)
            );
            CREATE INDEX IF NOT EXISTS idx_oi_order ON order_items(order_id);

            CREATE TABLE IF NOT EXISTS daily_cogs (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                cogs_date       TEXT    NOT NULL UNIQUE,
                total_cogs      REAL    NOT NULL,
                notes           TEXT    DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS settings (
                key             TEXT    PRIMARY KEY,
                value           TEXT    NOT NULL
            );
            """)

    # ---- seed data --------------------------------------------------
    def _seed_if_empty(self):
        """Seed admin, categories, sample menu, and default settings
        only if the database has no users yet (i.e. first run)."""
        row = self.query_one("SELECT COUNT(*) AS n FROM users;")
        if row and row["n"] > 0:
            return  # already seeded

        with self.transaction() as conn:
            # --- admin user ---
            conn.execute(
                "INSERT INTO users (username, password_hash, role, created_at) "
                "VALUES (?, ?, ?, ?);",
                (DEFAULT_ADMIN_USERNAME, hash_password(DEFAULT_ADMIN_PASSWORD),
                 "admin", datetime.now().isoformat()),
            )

            # --- categories ---
            cats = [
                ("Burgers", 1),
                ("Pizza", 2),
                ("Sandwiches", 3),
                ("Sides", 4),
                ("Drinks", 5),
                ("Desserts", 6),
            ]
            for name, order in cats:
                conn.execute(
                    "INSERT INTO categories (name, sort_order) VALUES (?, ?);",
                    (name, order),
                )

            # --- sample menu items ---
            # (name, category_name, price, description)
            menu = [
                # Burgers
                ("Zinger Burger",       "Burgers",    350, "Crispy fried chicken fillet, lettuce, mayo"),
                ("Beef Burger",         "Burgers",    450, "Grilled beef patty, cheese, pickles"),
                ("Chicken Cheese Burger","Burgers",   400, "Chicken patty with double cheese"),
                ("Mujahid Special Burger","Burgers",  550, "Double patty, special sauce, jalapenos"),
                # Pizza
                ("Pepperoni Pizza (S)", "Pizza",      650, "Small 8-inch pepperoni pizza"),
                ("Pepperoni Pizza (L)", "Pizza",     1100, "Large 12-inch pepperoni pizza"),
                ("Chicken Tikka Pizza", "Pizza",      950, "Medium 10-inch chicken tikka"),
                ("Vegetable Pizza",     "Pizza",      800, "Medium 10-inch veggie delight"),
                # Sandwiches
                ("Chicken Shawarma",    "Sandwiches", 250, "Arabic-style chicken wrap"),
                ("Club Sandwich",       "Sandwiches", 350, "Triple-decker chicken & egg"),
                ("Grilled Cheese Sandwich","Sandwiches",280,"Toasted cheese sandwich"),
                # Sides
                ("French Fries (R)",    "Sides",      150, "Regular crispy fries"),
                ("French Fries (L)",    "Sides",      220, "Large crispy fries"),
                ("Chicken Nuggets (6pc)","Sides",     200, "6-piece crispy nuggets"),
                ("Onion Rings",         "Sides",      180, "Crispy battered onion rings"),
                # Drinks
                ("Cola (Reg)",          "Drinks",      80, "Regular 250ml cola"),
                ("Cola (Lrg)",          "Drinks",     120, "Large 500ml cola"),
                ("Mineral Water",       "Drinks",      60, "500ml bottled water"),
                ("Mango Lassi",         "Drinks",     150, "Traditional yogurt drink"),
                ("Fresh Lime Soda",     "Drinks",     130, "Refreshing lime & soda"),
                # Desserts
                ("Chocolate Brownie",   "Desserts",   200, "Warm chocolate brownie"),
                ("Ice Cream Scoop",     "Desserts",   120, "Single scoop vanilla/chocolate"),
            ]
            now = datetime.now().isoformat()
            for name, cat_name, price, desc in menu:
                conn.execute(
                    "INSERT INTO menu_items (name, category_id, price, description, is_active, created_at) "
                    "VALUES (?, (SELECT id FROM categories WHERE name=?), ?, ?, 1, ?);",
                    (name, cat_name, price, desc, now),
                )

            # --- default settings ---
            defaults = {
                "restaurant_name":    RESTAURANT_NAME,
                "restaurant_tagline": RESTAURANT_TAGLINE,
                "restaurant_address": RESTAURANT_ADDRESS,
                "restaurant_phone":   RESTAURANT_PHONE,
                "restaurant_email":   RESTAURANT_EMAIL,
                "tax_rate":           str(DEFAULT_TAX_RATE),
                "currency_symbol":    "Rs.",
                "thank_you_message":  "Thank you for dining at Mujahid Foods!",
            }
            for k, v in defaults.items():
                conn.execute(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?);",
                    (k, v),
                )

    # ---- settings helpers ------------------------------------------
    def get_setting(self, key: str, default: str = "") -> str:
        row = self.query_one("SELECT value FROM settings WHERE key=?;", (key,))
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?);",
                (key, value),
            )

    def get_tax_rate(self) -> float:
        try:
            return float(self.get_setting("tax_rate", "0.0"))
        except (ValueError, TypeError):
            return 0.0

    # ---- queue helpers ---------------------------------------------
    def next_queue_number(self) -> int:
        """Return the next queue number for today.
        Queue numbers reset each calendar day, starting at 1."""
        today = date.today().isoformat()
        row = self.query_one(
            "SELECT COUNT(*) AS n FROM orders WHERE date(order_date)=?;",
            (today,),
        )
        return (row["n"] if row else 0) + 1

    # ---- close ------------------------------------------------------
    def close(self):
        with self._lock:
            if self._conn:
                self._conn.close()
                self._conn = None


# ----------------------------------------------------------------------
# Module-level singleton accessor
# ----------------------------------------------------------------------
_singleton: Optional[DatabaseManager] = None
_singleton_lock = threading.Lock()


def get_db() -> DatabaseManager:
    """Return the process-wide DatabaseManager singleton."""
    global _singleton
    if _singleton is None:
        with _singleton_lock:
            if _singleton is None:
                _singleton = DatabaseManager()
    return _singleton
