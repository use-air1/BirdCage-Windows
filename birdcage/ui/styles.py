DARK_STYLESHEET = """
QWidget {
    background-color: #121216;
    color: #f4f4f6;
    font-family: "Segoe UI Variable", "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}
QFrame#PopoverCard {
    background-color: #141419;
    border: 1px solid #2b2b35;
    border-radius: 14px;
}
QFrame#Card {
    background-color: #1a1a22;
    border: 1px solid #2a2a34;
    border-radius: 12px;
}
QFrame#RoastBanner {
    background-color: rgba(239, 68, 68, 0.12);
    border: 1px solid rgba(239, 68, 68, 0.35);
    border-radius: 10px;
}
QFrame#InfoBanner {
    background-color: rgba(59, 130, 246, 0.14);
    border: 1px solid rgba(59, 130, 246, 0.35);
    border-radius: 8px;
}
QFrame#SuccessBanner {
    background-color: rgba(34, 197, 94, 0.14);
    border: 1px solid rgba(34, 197, 94, 0.35);
    border-radius: 8px;
}
QFrame#WarningBanner {
    background-color: rgba(245, 158, 11, 0.14);
    border: 1px solid rgba(245, 158, 11, 0.38);
    border-radius: 8px;
}
QFrame#ErrorBanner {
    background-color: rgba(239, 68, 68, 0.14);
    border: 1px solid rgba(239, 68, 68, 0.4);
    border-radius: 8px;
}
QLabel#Muted { color: #9a9aa6; }
QLabel#SectionTitle {
    color: #9a9aa6;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLineEdit, QPlainTextEdit {
    background-color: #1c1c24;
    border: 1px solid #2f2f3c;
    border-radius: 8px;
    padding: 7px 10px;
    color: #f4f4f6;
    selection-background-color: #ef4444;
}
QLineEdit:focus, QPlainTextEdit:focus { border: 1px solid #52526a; }
QPushButton {
    background-color: #23232e;
    border: 1px solid #343444;
    border-radius: 8px;
    padding: 7px 12px;
    color: #f4f4f6;
    font-weight: 600;
}
QPushButton:hover { background-color: #2c2c3a; }
QPushButton:disabled {
    color: #6b6b78;
    background-color: #1a1a22;
    border-color: #24242e;
}
QPushButton#GreenPrimary {
    background-color: #16a34a;
    border: 1px solid #22c55e;
    color: #ffffff;
    font-weight: 700;
    padding: 10px 14px;
}
QPushButton#GreenPrimary:hover { background-color: #15803d; }
QPushButton#RedOutline {
    background-color: rgba(239, 68, 68, 0.14);
    border: 1px solid rgba(239, 68, 68, 0.5);
    color: #fca5a5;
    font-weight: 700;
    padding: 10px 14px;
}
QPushButton#RedOutline:hover { background-color: rgba(239, 68, 68, 0.24); }
QPushButton#RedPrimary {
    background-color: #dc2626;
    border: 1px solid #ef4444;
    color: #ffffff;
    font-weight: 700;
    padding: 10px 14px;
}
QPushButton#RedPrimary:hover { background-color: #b91c1c; }
QPushButton#RedPrimary:disabled {
    background-color: #2a1c1e;
    border-color: #3d2427;
    color: #7a5458;
}
QPushButton#SubtleBtn {
    background-color: transparent;
    border: none;
    color: #9a9aa6;
    font-weight: 500;
    padding: 4px 6px;
}
QPushButton#SubtleBtn:hover {
    color: #f4f4f6;
    background-color: rgba(255,255,255,0.06);
}
QCheckBox { spacing: 8px; color: #f4f4f6; }
QRadioButton { spacing: 8px; padding: 6px 8px; border-radius: 8px; }
QRadioButton:hover { background-color: rgba(255,255,255,0.04); }
QProgressBar {
    background-color: #1e1e28;
    border: 1px solid #303040;
    border-radius: 6px;
    height: 14px;
    text-align: center;
}
QProgressBar::chunk { background-color: #ef4444; border-radius: 5px; }
QScrollArea { border: none; background: transparent; }

QPushButton#SiteOn {
    background-color: rgba(34, 197, 94, 0.16);
    border: 1px solid rgba(34, 197, 94, 0.55);
    color: #bbf7d0;
    font-weight: 700;
    padding: 6px 10px;
    border-radius: 8px;
}
QPushButton#SiteOn:hover {
    background-color: rgba(34, 197, 94, 0.24);
}
QPushButton#SiteLocked {
    background-color: rgba(239, 68, 68, 0.14);
    border: 1px solid rgba(239, 68, 68, 0.45);
    color: #fecaca;
    font-weight: 700;
    padding: 6px 10px;
    border-radius: 8px;
}
QPushButton#SiteOff {
    background-color: #191921;
    border: 1px solid #2c2c38;
    color: #7d7d8c;
    font-weight: 600;
    padding: 6px 10px;
    border-radius: 8px;
}
QPushButton#SiteOff:hover {
    background-color: #22222d;
    color: #d4d4dc;
}
"""
