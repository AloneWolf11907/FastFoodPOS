"""
config.py
=========
Global configuration for the Mujahid Foods POS application.

This module centralizes every tunable constant used across the app:
  - Restaurant identity (name, tagline, contact)
  - Currency / locale settings
  - Default tax rate (editable at runtime via Settings)
  - Database file path
  - Theme color palette (Warm Food Brand)
  - Default admin credentials (seeded on first run, changeable in-app)

Keeping all configuration here means we never hard-code these values inside
business logic — to rebrand or localize the app, edit this single file.
"""

from pathlib import Path

# ----------------------------------------------------------------------
# Application metadata
# ----------------------------------------------------------------------
APP_NAME = "Mujahid Foods POS"
APP_VERSION = "1.0.0"
APP_AUTHOR = "Mujahid Foods"

# Restaurant identity shown on receipts, dashboard, and title bars
RESTAURANT_NAME = "Mujahid Foods"
RESTAURANT_TAGLINE = "Fresh. Fast. Delicious."
RESTAURANT_ADDRESS = "Main Boulevard, Food Street, Lahore"
RESTAURANT_PHONE = "+92 300 1234567"
RESTAURANT_EMAIL = "info@mujahidfoods.com"

# ----------------------------------------------------------------------
# Financial / locale settings
# ----------------------------------------------------------------------
CURRENCY_SYMBOL = "Rs."
CURRENCY_CODE = "PKR"
CURRENCY_DECIMALS = 0           # PKR is rarely shown with paisa at POS

# Default tax rate (percentage). 0% by user choice — editable in Settings.
DEFAULT_TAX_RATE = 0.0

# ----------------------------------------------------------------------
# Filesystem paths
# ----------------------------------------------------------------------
# Base directory = folder that contains this config.py
BASE_DIR = Path(__file__).resolve().parent

# SQLite database file (auto-created on first run)
DB_PATH = BASE_DIR / "data" / "mujahid_pos.db"

# Directory for exported reports (PDF / CSV)
EXPORT_DIR = BASE_DIR / "exports"
EXPORT_DIR.mkdir(exist_ok=True)

# ----------------------------------------------------------------------
# Thermal printer settings (80mm receipt roll)
# ----------------------------------------------------------------------
RECEIPT_WIDTH_MM = 80
RECEIPT_PAPER_WIDTH_PX = 576     # 80mm at ~203 DPI (standard thermal)
THERMAL_PRINTER_NAME = None      # None = use system default printer

# ----------------------------------------------------------------------
# Theme palette — Warm Food Brand
# ----------------------------------------------------------------------
COLORS = {
    "primary":      "#D32F2F",   # Deep red (brand)
    "primary_dark": "#9A0007",
    "primary_light":"#FF6659",
    "accent":       "#FF9800",   # Warm orange
    "accent_dark":  "#F57C00",
    "yellow":       "#FFC107",   # Appetizing yellow
    "bg":           "#FFF8F0",   # Warm cream background
    "surface":      "#FFFFFF",   # Card / panel surface
    "text":         "#212121",   # Primary text
    "text_light":   "#757575",   # Secondary text
    "success":      "#388E3C",   # Green (paid / completed)
    "warning":      "#F57C00",
    "danger":       "#D32F2F",
    "info":         "#1976D2",
    "border":       "#E0E0E0",
}

# ----------------------------------------------------------------------
# Default admin credentials
# These are seeded into the `users` table on first run ONLY.
# The user is expected to change the password after first login.
# ----------------------------------------------------------------------
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin123"

# Session settings
SESSION_TIMEOUT_MINUTES = 30     # Auto-logout after inactivity (admin)

# Queue number resets every day at midnight (handled in db queries)
QUEUE_RESET_DAILY = True
