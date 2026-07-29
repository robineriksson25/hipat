"""Central HiPAT GUI theme.

Single source of truth for the application color palette, fonts and reusable
widget styles. Apply :func:`apply_theme` once on the ``QApplication`` instance to
give every window a congruent look; use the button style helpers for the few
buttons that need the highlighted (celadon) accent instead of the standard grey.
"""

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication
import os

_ASSET_DIR = os.path.join(os.path.dirname(__file__), "assets")
_CHECK_ICON = os.path.join(_ASSET_DIR, "checkmark.svg").replace("\\", "/")
_RADIO_ICON = os.path.join(_ASSET_DIR, "radiodot.svg").replace("\\", "/")

# --- Palette ---------------------------------------------------------------
CELADON = "#00ffda"            # button-highlighted + highlighted elements
CELADON_HOVER = "#00ebc7"      # slightly lighter celadon for hover feedback
BUTTON_STANDARD = "#666666"    # standard (secondary) button background
HEADER_BG = "#1a1d23"          # header / tab bar / menu background
CONTENT_BG = "#262930"         # content background + text placed on buttons
TEXT_ON_BUTTON = "#262930"     # dark text drawn on top of celadon buttons
STANDARD_TEXT = "#ffffff"      # standard text color

BUTTON_DISABLED_BG = "#3a3d44"
BUTTON_DISABLED_TEXT = "#808080"

FONT_FAMILY = "Gilroy"
_FONT_STACK = '"Gilroy", "Segoe UI", "Helvetica Neue", Arial, sans-serif'


# --- Reusable button styles ------------------------------------------------
def highlighted_button(font_size: int = 13, padding: str = "6px 12px") -> str:
    """QSS for a highlighted (celadon) call-to-action button."""
    return f"""
        QPushButton {{
            background-color: {CELADON};
            color: {TEXT_ON_BUTTON};
            font-weight: bold;
            font-size: {font_size}px;
            border: none;
            border-radius: 4px;
            padding: {padding};
        }}
        QPushButton:hover {{ background-color: {CELADON_HOVER}; }}
        QPushButton:disabled {{
            background-color: {BUTTON_DISABLED_BG};
            color: {BUTTON_DISABLED_TEXT};
        }}
    """


def standard_button(font_size: int = 13, padding: str = "6px 12px") -> str:
    """QSS for a standard (grey) button that highlights celadon on hover."""
    return f"""
        QPushButton {{
            background-color: {BUTTON_STANDARD};
            color: {STANDARD_TEXT};
            font-weight: bold;
            font-size: {font_size}px;
            border: none;
            border-radius: 4px;
            padding: {padding};
        }}
        QPushButton:hover {{ background-color: {CELADON}; color: {TEXT_ON_BUTTON}; }}
        QPushButton:disabled {{
            background-color: {BUTTON_DISABLED_BG};
            color: {BUTTON_DISABLED_TEXT};
        }}
    """


# Highlight applied to the currently active input field.
ACTIVE_INPUT_STYLE = (
    f"border: 2px solid {CELADON}; background-color: {CONTENT_BG}; "
    f"color: {STANDARD_TEXT}; font-weight: bold; padding: 6px; border-radius: 3px;"
)


def _global_stylesheet() -> str:
    return f"""
        * {{ font-family: {_FONT_STACK}; }}

        QMainWindow, QDialog, QWidget {{
            background-color: {CONTENT_BG};
            color: {STANDARD_TEXT};
        }}

        QMenuBar, QMenu {{ background-color: {HEADER_BG}; color: {STANDARD_TEXT}; }}
        QMenuBar::item:selected, QMenu::item:selected {{
            background-color: {CELADON}; color: {TEXT_ON_BUTTON};
        }}
        QMenu {{ border: 1px solid {BUTTON_STANDARD}; }}

        QTabWidget::pane {{ border: 1px solid {HEADER_BG}; background-color: {CONTENT_BG}; }}
        QTabBar::tab {{
            background-color: {HEADER_BG}; color: {STANDARD_TEXT};
            padding: 8px 16px; border: none; font-weight: bold;
        }}
        QTabBar::tab:selected {{
            background-color: {CELADON}; color: {TEXT_ON_BUTTON}; font-weight: bold;
        }}
        QTabBar::tab:hover:!selected {{ background-color: #33373f; }}

        QGroupBox {{
            border: 1px solid {BUTTON_STANDARD}; border-radius: 4px;
            margin-top: 10px; padding-top: 8px; font-weight: bold;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {CELADON}; font-weight: bold;
        }}
        QGroupBox > * {{ font-weight: normal; }}

        QPushButton {{
            background-color: {BUTTON_STANDARD}; color: {STANDARD_TEXT};
            border: none; border-radius: 4px; padding: 6px 12px;
        }}
        QPushButton:hover {{ background-color: {CELADON}; color: {TEXT_ON_BUTTON}; }}
        QPushButton:disabled {{
            background-color: {BUTTON_DISABLED_BG}; color: {BUTTON_DISABLED_TEXT};
        }}

        QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
            background-color: {HEADER_BG}; color: {STANDARD_TEXT};
            border: 1px solid {BUTTON_STANDARD}; border-radius: 3px; padding: 4px;
        }}
        QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus,
        QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
            border: 1px solid {CELADON};
        }}

        QListWidget, QTreeWidget, QTreeView, QTableWidget {{
            background-color: {HEADER_BG}; color: {STANDARD_TEXT};
            border: 1px solid {BUTTON_STANDARD};
        }}
        QListWidget::item:selected, QTreeWidget::item:selected,
        QTreeView::item:selected, QTableWidget::item:selected {{
            background-color: {CELADON}; color: {TEXT_ON_BUTTON};
        }}
        QHeaderView::section {{
            background-color: {HEADER_BG}; color: {STANDARD_TEXT};
            border: none; padding: 4px;
        }}

        QCheckBox, QRadioButton, QLabel {{ color: {STANDARD_TEXT}; background: transparent; }}
        QCheckBox::indicator, QRadioButton::indicator {{
            width: 16px; height: 16px; background-color: #ffffff; border: 1px solid {BUTTON_STANDARD};
        }}
        QCheckBox::indicator {{ border-radius: 3px; }}
        QRadioButton::indicator {{ border-radius: 8px; }}
        QCheckBox::indicator:checked {{ image: url({_CHECK_ICON}); }}
        QRadioButton::indicator:checked {{ image: url({_RADIO_ICON}); }}
        QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
            background-color: {BUTTON_DISABLED_BG}; border: 1px solid {BUTTON_STANDARD};
        }}

        QProgressBar {{
            border: 1px solid {BUTTON_STANDARD}; border-radius: 4px;
            text-align: center; background-color: {HEADER_BG}; color: {STANDARD_TEXT};
            height: 18px;
        }}
        QProgressBar::chunk {{ background-color: {CELADON}; border-radius: 3px; }}

        QScrollBar:vertical, QScrollBar:horizontal {{ background: {HEADER_BG}; border: none; }}
        QScrollBar::handle {{ background: {BUTTON_STANDARD}; border-radius: 4px; }}
        QScrollBar::handle:hover {{ background: {CELADON}; }}
    """


def apply_theme(app: QApplication) -> None:
    """Register the Gilroy font, set it as the default and apply the global QSS."""
    if FONT_FAMILY not in QFontDatabase.families():
        # Font not installed on this system: still request it so a matching
        # install is used, otherwise the QSS fallback stack takes over.
        pass
    app.setFont(QFont(FONT_FAMILY, 10))
    app.setStyleSheet(_global_stylesheet())
