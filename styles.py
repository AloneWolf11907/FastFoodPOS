"""
ui/styles.py
============
Centralized QSS (Qt Style Sheet) for the Warm Food Brand theme.

The QSS string is composed from the COLORS dict in config.py so the whole
palette can be re-themed by editing config.py alone.

Apply with:
    app.setStyleSheet(get_stylesheet())
"""
from __future__ import annotations

from config import COLORS


def get_stylesheet() -> str:
    primary       = COLORS["primary"]
    primary_dark  = COLORS["primary_dark"]
    primary_light = COLORS["primary_light"]
    accent        = COLORS["accent"]
    accent_dark   = COLORS["accent_dark"]
    yellow        = COLORS["yellow"]
    bg            = COLORS["bg"]
    surface       = COLORS["surface"]
    text          = COLORS["text"]
    text_light    = COLORS["text_light"]
    success       = COLORS["success"]
    danger        = COLORS["danger"]
    border        = COLORS["border"]

    return f"""
    /* ===== Global ===== */
    QWidget {{
        font-family: 'Segoe UI', 'Inter', 'Arial', sans-serif;
        font-size: 13px;
        color: {text};
        background-color: {bg};
    }}

    /* ===== Window frames ===== */
    QMainWindow, QDialog {{
        background-color: {bg};
    }}

    /* ===== Buttons ===== */
    QPushButton {{
        background-color: {primary};
        color: white;
        border: none;
        border-radius: 6px;
        padding: 8px 16px;
        font-weight: 600;
        min-height: 22px;
    }}
    QPushButton:hover {{
        background-color: {primary_dark};
    }}
    QPushButton:pressed {{
        background-color: {primary_dark};
        padding-top: 9px;
        padding-bottom: 7px;
    }}
    QPushButton:disabled {{
        background-color: #BDBDBD;
        color: #EEEEEE;
    }}

    QPushButton[variant="accent"] {{
        background-color: {accent};
        color: {text};
    }}
    QPushButton[variant="accent"]:hover {{
        background-color: {accent_dark};
    }}

    QPushButton[variant="success"] {{
        background-color: {success};
        color: white;
    }}
    QPushButton[variant="danger"] {{
        background-color: {danger};
        color: white;
    }}
    QPushButton[variant="danger"]:hover {{
        background-color: {primary_dark};
    }}
    QPushButton[variant="ghost"] {{
        background-color: transparent;
        color: {primary};
        border: 1px solid {primary};
    }}
    QPushButton[variant="ghost"]:hover {{
        background-color: {primary};
        color: white;
    }}

    /* Menu tile buttons (large tappable cards) */
    QPushButton[variant="tile"] {{
        background-color: {surface};
        color: {text};
        border: 2px solid {border};
        border-radius: 10px;
        padding: 14px;
        text-align: left;
        font-weight: 600;
        font-size: 14px;
    }}
    QPushButton[variant="tile"]:hover {{
        border-color: {primary};
        background-color: #FFF3E0;
    }}
    QPushButton[variant="tile"]:pressed {{
        background-color: #FFE0B2;
    }}

    /* ===== Line edits / inputs ===== */
    QLineEdit, QSpinBox, QDoubleSpinBox, QTextEdit, QComboBox {{
        background-color: {surface};
        border: 1px solid {border};
        border-radius: 4px;
        padding: 6px 8px;
        selection-background-color: {primary};
        selection-color: white;
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
    QTextEdit:focus, QComboBox:focus {{
        border: 2px solid {primary};
        padding: 5px 7px;
    }}

    /* ===== Labels ===== */
    QLabel {{
        background-color: transparent;
    }}
    QLabel[role="title"] {{
        font-size: 22px;
        font-weight: 700;
        color: {primary_dark};
    }}
    QLabel[role="subtitle"] {{
        font-size: 15px;
        font-weight: 600;
        color: {text};
    }}
    QLabel[role="muted"] {{
        color: {text_light};
    }}
    QLabel[role="kpi-value"] {{
        font-size: 28px;
        font-weight: 800;
        color: {primary};
    }}
    QLabel[role="kpi-label"] {{
        font-size: 11px;
        color: {text_light};
        text-transform: uppercase;
        letter-spacing: 1px;
    }}

    /* ===== Tables ===== */
    QTableWidget {{
        background-color: {surface};
        alternate-background-color: #FFF3E0;
        border: 1px solid {border};
        border-radius: 4px;
        gridline-color: {border};
        selection-background-color: {primary};
        selection-color: white;
    }}
    QHeaderView::section {{
        background-color: {primary};
        color: white;
        padding: 6px;
        border: none;
        font-weight: 600;
    }}
    QTableWidget::item {{
        padding: 6px;
    }}

    /* ===== Sidebar navigation ===== */
    QListWidget#sidebar {{
        background-color: {primary_dark};
        color: white;
        border: none;
        font-size: 14px;
        font-weight: 600;
        outline: none;
    }}
    QListWidget#sidebar::item {{
        padding: 16px 20px;
        border-bottom: 1px solid rgba(255,255,255,0.08);
    }}
    QListWidget#sidebar::item:hover {{
        background-color: {primary};
    }}
    QListWidget#sidebar::item:selected {{
        background-color: {accent};
        color: {text};
        border-left: 4px solid {yellow};
    }}

    /* ===== Tabs ===== */
    QTabWidget::pane {{
        border: 1px solid {border};
        border-radius: 4px;
        background: {surface};
    }}
    QTabBar::tab {{
        background: {bg};
        color: {text_light};
        padding: 8px 18px;
        margin-right: 2px;
        border-top-left-radius: 4px;
        border-top-right-radius: 4px;
        font-weight: 600;
    }}
    QTabBar::tab:selected {{
        background: {surface};
        color: {primary};
        border-bottom: 2px solid {primary};
    }}

    /* ===== Scrollbars ===== */
    QScrollBar:vertical {{
        background: {bg};
        width: 10px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {border};
        min-height: 30px;
        border-radius: 5px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {primary_light};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar:horizontal {{
        background: {bg};
        height: 10px;
    }}
    QScrollBar::handle:horizontal {{
        background: {border};
        min-width: 30px;
        border-radius: 5px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {primary_light};
    }}

    /* ===== Group boxes / cards ===== */
    QGroupBox {{
        background-color: {surface};
        border: 1px solid {border};
        border-radius: 8px;
        margin-top: 14px;
        padding: 14px 10px 10px 10px;
        font-weight: 600;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
        color: {primary_dark};
    }}

    /* ===== MessageBox ===== */
    QMessageBox {{
        background-color: {surface};
    }}
    QMessageBox QLabel {{
        font-size: 14px;
    }}

    /* ===== Status bar ===== */
    QStatusBar {{
        background-color: {primary_dark};
        color: white;
    }}
    QStatusBar QLabel {{
        color: white;
    }}

    /* ===== Frame cards ===== */
    QFrame[variant="card"] {{
        background-color: {surface};
        border: 1px solid {border};
        border-radius: 8px;
    }}
    QFrame[variant="kpi"] {{
        background-color: {surface};
        border: 1px solid {border};
        border-left: 4px solid {primary};
        border-radius: 6px;
    }}
    QFrame[variant="kpi-accent"] {{
        background-color: {surface};
        border: 1px solid {border};
        border-left: 4px solid {accent};
        border-radius: 6px;
    }}
    QFrame[variant="kpi-success"] {{
        background-color: {surface};
        border: 1px solid {border};
        border-left: 4px solid {success};
        border-radius: 6px;
    }}
    """
