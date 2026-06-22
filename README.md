# Mujahid Foods POS — Desktop Application

A complete, production-ready Point-of-Sale desktop application for fast food restaurants, built with **Python + PyQt6** and **SQLite** for offline-first operation.

> **Restaurant:** Mujahid Foods  ·  **Currency:** PKR (Rs.)  ·  **Theme:** Warm Food Brand  ·  **Tax:** 0% default (configurable)

---

## Features

| Module | What it does |
|--------|--------------|
| **Order Entry** | Tap-to-add menu items, quantity control, live subtotal, save order = auto queue number + receipt print |
| **Queue Display** | Live board of all orders with status (Pending → Preparing → Ready → Completed), filter & advance |
| **Receipt Printing** | 80mm thermal + standard A4 printer support, includes restaurant name, items, qty, prices, subtotal, tax, total, queue #, date/time, thank-you message |
| **Menu Management** | CRUD for items (name, category, price, description), per-product sales counter (today / month / year) |
| **Reports** | Daily / Monthly / Yearly sales reports, day-by-day & month-by-month breakdown, profit & loss (input COGS), export to PDF & CSV |
| **Dashboard** | Today's sales, total orders, top-selling products, P&L summary, weekly/monthly sales trend charts |
| **Admin Auth** | Login dialog protects reports & settings; default `admin / admin123`, changeable in-app |
| **Error Handling** | Try/except on every DB op & print op, parameterized SQL queries, input validation on every form |

---

## Project Structure

```
mujahid_pos/
├── main.py                     # Entry point
├── config.py                   # All tunable constants
├── requirements.txt
├── README.md
├── database/
│   ├── __init__.py
│   └── db_manager.py           # SQLite connection, schema, seed data
├── models/
│   ├── __init__.py
│   ├── menu.py                 # MenuItem dataclass + queries
│   ├── order.py                # Order + OrderItem dataclasses + queries
│   └── user.py                 # User + auth queries
├── ui/
│   ├── __init__.py
│   ├── styles.py               # QSS theme (Warm Food Brand)
│   ├── main_window.py          # Navigation shell
│   ├── login_dialog.py         # Admin login
│   ├── dashboard_view.py
│   ├── order_view.py
│   ├── queue_view.py
│   ├── menu_view.py
│   ├── reports_view.py
│   └── settings_view.py
├── utils/
│   ├── __init__.py
│   ├── receipt_printer.py      # Thermal + standard printing
│   ├── pdf_export.py           # PDF & CSV export
│   └── helpers.py              # Currency fmt, date fmt, validators
└── data/                       # SQLite DB lives here (auto-created)
```

---

## Setup

```bash
# 1. Create & activate virtual environment
python -m venv venv
source venv/bin/activate          # Linux/macOS
venv\Scripts\activate             # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the application
python main.py
```

On first launch the database is auto-created at `data/mujahid_pos.db` with the full schema and a sample fast-food menu (~20 items). Default admin login: **admin / admin123**.

---

## Usage Quickstart

1. **Place an order** — Dashboard → "New Order" → tap menu items → set quantity → "Confirm & Print". The receipt prints and a queue number is assigned.
2. **Manage the queue** — "Queue" tab shows all active orders. Use the status buttons to advance each order through Pending → Preparing → Ready → Completed.
3. **Edit the menu** — "Menu" tab (admin only) → Add / Edit / Delete items.
4. **View reports** — "Reports" tab (admin only) → pick a day / month / year → see totals, drill into breakdown, export PDF/CSV.
5. **Configure** — "Settings" tab (admin only) → change tax rate, restaurant info, admin password.

---

## Database Schema (auto-created)

- `users(id, username, password_hash, role, created_at)`
- `categories(id, name, sort_order)`
- `menu_items(id, name, category_id, price, description, is_active, created_at)`
- `orders(id, queue_number, order_date, subtotal, tax_rate, tax_amount, total, status, payment_method, notes)`
- `order_items(id, order_id, menu_item_id, name_snapshot, price_snapshot, quantity, line_total)`
- `daily_cogs(id, cogs_date, total_cogs, notes)` — manual cost-of-goods entry for P&L
- `settings(key, value)` — key/value store for runtime config (tax rate, restaurant info, etc.)

All queries use **parameterized placeholders** (`?`) to prevent SQL injection.

---

## Tech Notes

- **Offline-first** — SQLite is bundled, no server required.
- **Printer support** — uses `QPrinter` / `QTextDocument`; thermal 80mm output via custom HTML at 576px width.
- **Charts** — `PyQt6-Charts` for dashboard trends.
- **Reports** — `ReportLab` for PDF, stdlib `csv` for CSV.
- **Cross-platform** — runs on Windows / Linux / macOS wherever PyQt6 installs.

---

© Mujahid Foods. Internal use only.
