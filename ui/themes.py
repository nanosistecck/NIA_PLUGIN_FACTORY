# -*- coding: utf-8 -*-
"""Tokens e QSS centralizado da NIA Plugin Factory.

Paletas EXATAS de ``design/COLORS.json`` (espelhadas aqui para que a UI
não faça I/O em tempo de execução). Glassmorphism moderado: uma camada
com alpha suave sobre um fundo opaco, sem blur contínuo e com fallback
opaco caso o estilo com alpha não seja aplicado.
"""
from __future__ import annotations

from typing import Any

__all__ = ["Tokens", "TEMAS", "qss", "aplicar"]

# Espelho literal de design/COLORS.json — verificado por tests/test_ui.py.
_PALETAS: dict[str, dict[str, str]] = {
    "dark": {
        "background": "#0B1018",
        "surface": "#121C29",
        "card": "#192636",
        "border": "#2A3A4D",
        "primary": "#65BFFF",
        "secondary": "#8B7CF6",
        "success": "#42C99A",
        "warning": "#F2B65B",
        "error": "#F07178",
        "text": "#EAF2FC",
        "muted": "#94A6BC",
        "hover": "#23384E",
    },
    "light": {
        "background": "#F3F6FA",
        "surface": "#FFFFFF",
        "card": "#EAF0F6",
        "border": "#CBD5E1",
        "primary": "#145C99",
        "secondary": "#5944B0",
        "success": "#146C4B",
        "warning": "#875000",
        "error": "#A32135",
        "text": "#142235",
        "muted": "#485D73",
        "hover": "#DCE8F4",
    },
}

TEMAS = ("dark", "light")

# Grid 4px / tipografia do DESIGN_SYSTEM.md
FONT = "'Segoe UI Variable', 'Segoe UI', system-ui, sans-serif"
FONT_MONO = "'Cascadia Mono', Consolas, monospace"
TITULO = 24
SUBTITULO = 18
TEXTO = 14
META = 12
RAIO_CARD = 12
RAIO_BOTAO = 8
ALTURA_BOTAO = 36
MARGEM = 24


def _rgb(hex_color: str) -> tuple[int, int, int]:
    valor = hex_color.lstrip("#")
    return int(valor[0:2], 16), int(valor[2:4], 16), int(valor[4:6], 16)


class Tokens:
    """Paleta semântica de um tema. Nenhuma cor é inventada fora da paleta."""

    def __init__(self, tema: str = "dark"):
        self.theme = tema if tema in _PALETAS else "dark"
        paleta = _PALETAS[self.theme]
        for nome, valor in paleta.items():
            setattr(self, nome, valor)
        self.is_dark = self.theme == "dark"
        # Texto legível sobre o primário (AA nos dois temas).
        self.on_primary = "#0B1018" if self.is_dark else "#FFFFFF"

    @classmethod
    def for_theme(cls, tema: str) -> "Tokens":
        return cls(tema)

    def cor(self, nome: str) -> str:
        """Cor semântica por nome; nomes desconhecidos caem no texto normal."""
        return getattr(self, nome, self.text)

    def alpha(self, nome: str, opacidade: float) -> str:
        """Cor com alpha para o efeito de vidro moderado (sem blur)."""
        r, g, b = _rgb(self.cor(nome))
        return f"rgba({r}, {g}, {b}, {max(0.0, min(1.0, opacidade)):.2f})"

    @property
    def glass_card(self) -> str:
        return self.alpha("card", 0.92)


def _bloco(t: Tokens) -> str:
    """Folha de estilos completa para um tema."""
    vidro = t.glass_card
    foco = f"2px solid {t.primary}"
    return f"""
/* ─── Base ─────────────────────────────────────────── */
* {{
    font-family: {FONT};
    font-size: {TEXTO}px;
    color: {t.text};
    outline: none;
    selection-background-color: {t.hover};
    selection-color: {t.text};
}}
QMainWindow, QDialog, QToolTip {{ background-color: {t.background}; }}
QWidget {{ background-color: transparent; }}
#appCanvas {{ background-color: {t.background}; }}

/* Scrollbars discretas */
QScrollBar:vertical {{ width: 8px; background: transparent; margin: 0; }}
QScrollBar::handle:vertical {{
    background: {t.border}; border-radius: 4px; min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{ background: {t.hover}; }}
QScrollBar:vertical:hover {{ background: {t.hover}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ height: 8px; background: transparent; margin: 0; }}
QScrollBar::handle:horizontal {{
    background: {t.border}; border-radius: 4px; min-width: 24px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

/* ─── Botões ───────────────────────────────────────── */
QPushButton {{
    background-color: {t.surface};
    color: {t.text};
    border: 1px solid {t.border};
    border-radius: {RAIO_BOTAO}px;
    padding: 8px 16px;
    min-height: {ALTURA_BOTAO - 16}px;
}}
QPushButton:hover {{ background-color: {t.hover}; }}
QPushButton:pressed {{ background-color: {t.card}; }}
QPushButton:disabled {{ color: {t.muted}; background-color: {t.card}; border-color: {t.border}; }}
QPushButton[class="primary"] {{
    background-color: {t.primary}; color: {t.on_primary}; border: 1px solid {t.primary};
    font-weight: 600;
}}
QPushButton[class="primary"]:hover {{ background-color: {t.hover}; color: {t.text}; }}
QPushButton[class="primary"]:disabled {{ background-color: {t.card}; color: {t.muted}; border-color: {t.border}; }}
QPushButton[class="ghost"] {{
    background: transparent; border: 1px solid transparent; color: {t.muted};
    padding: 8px;
}}
QPushButton[class="ghost"]:hover {{ background-color: {t.hover}; color: {t.text}; }}
QPushButton[class="danger"] {{ background-color: {t.error}; color: {t.surface}; border-color: {t.error}; }}
QPushButton[class="danger"]:hover {{ background-color: {t.hover}; color: {t.error}; }}

/* ─── Entradas ─────────────────────────────────────── */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {t.surface};
    color: {t.text};
    border: 1px solid {t.border};
    border-radius: {RAIO_BOTAO}px;
    padding: 8px 12px;
    min-height: {ALTURA_BOTAO}px;
}}
QLineEdit:hover, QComboBox:hover {{ border-color: {t.hover}; }}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border: {foco}; }}
QLineEdit:disabled, QTextEdit:disabled, QComboBox:disabled {{ color: {t.muted}; background-color: {t.card}; }}
QLineEdit[error="true"], QLineEdit[hasError="true"],
QComboBox[error="true"], QComboBox[hasError="true"] {{ border: 2px solid {t.error}; }}
QLineEdit#buscaGlobal {{ min-height: {ALTURA_BOTAO}px; }}
QComboBox QAbstractItemView {{
    background-color: {t.surface};
    border: 1px solid {t.border};
    border-radius: {RAIO_BOTAO}px;
    selection-background-color: {t.hover};
    selection-color: {t.text};
}}
QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 4px 12px; }}

/* ─── Texto ────────────────────────────────────────── */
QLabel[class="titulo"] {{ font-size: {TITULO}px; font-weight: 600; color: {t.text}; }}
QLabel[class="subtitulo"] {{ font-size: {SUBTITULO}px; font-weight: 600; color: {t.text}; }}
QLabel[class="meta"] {{ font-size: {META}px; color: {t.muted}; }}
QLabel[class="mono"] {{ font-family: {FONT_MONO}; font-size: {META}px; }}
QLabel[class="muted"] {{ color: {t.muted}; }}

/* Status com texto + ícone e cor semântica */
QLabel[class="chip"] {{
    border-radius: 9999px; padding: 2px 10px; font-size: {META}px; font-weight: 600;
    border: 1px solid {t.border}; background-color: {t.card}; color: {t.muted};
}}
QLabel[status="sucesso"] {{ background-color: {t.alpha('success', 0.16)}; color: {t.success}; border-color: {t.success}; }}
QLabel[status="aviso"] {{ background-color: {t.alpha('warning', 0.16)}; color: {t.warning}; border-color: {t.warning}; }}
QLabel[status="erro"] {{ background-color: {t.alpha('error', 0.16)}; color: {t.error}; border-color: {t.error}; }}
QLabel[status="info"] {{ background-color: {t.alpha('primary', 0.16)}; color: {t.primary}; border-color: {t.primary}; }}

/* ─── Cards: fundo opaco + vidro moderado, sem blur ── */
QFrame[class="card"], QGroupBox[class="card"], QWidget[class="card"] {{
    background-color: {t.card};              /* fallback opaco */
    background-color: {vidro};               /* alpha suave, sem blur */
    border: 1px solid {t.border};
    border-radius: {RAIO_CARD}px;
    padding: 16px;
}}
QFrame[class="divider"] {{ background-color: {t.border}; max-height: 1px; border: none; }}
QGroupBox {{ border: 1px solid {t.border}; border-radius: {RAIO_CARD}px; margin-top: 12px; padding: 12px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; color: {t.muted}; font-size: {META}px; font-weight: 600; }}

/* ─── Tabelas: cabeçalho fixo, linhas de 40px ─────── */
QTableWidget, QTableView, QTreeWidget, QListWidget {{
    background-color: {t.surface};
    border: 1px solid {t.border};
    border-radius: {RAIO_CARD}px;
    gridline-color: {t.border};
    alternate-background-color: {t.card};
    selection-background-color: {t.hover};
    selection-color: {t.text};
    font-size: {TEXTO}px;
}}
QTableWidget::item, QTableView::item {{
    padding: 0 16px; min-height: 40px;
    border-bottom: 1px solid {t.border};
}}
QTableWidget::item:selected, QTableView::item:selected {{ background-color: {t.hover}; color: {t.text}; }}
QHeaderView {{ background-color: {t.surface}; border-bottom: 1px solid {t.border}; }}
QHeaderView::section {{
    background-color: {t.surface};
    color: {t.muted};
    font-size: {META}px;
    font-weight: 600;
    padding: 0 16px;
    height: 36px;
    border: none;
    border-right: 1px solid {t.border};
    border-bottom: 1px solid {t.border};
}}
QHeaderView::section:last {{ border-right: none; }}
QListWidget::item {{ padding: 8px 16px; min-height: 40px; border-radius: {RAIO_BOTAO}px; }}
QListWidget::item:selected {{ background-color: {t.hover}; color: {t.text}; }}

/* ─── Abas ─────────────────────────────────────────── */
QTabWidget::pane {{ border: 1px solid {t.border}; border-radius: 0 {RAIO_CARD}px {RAIO_CARD}px {RAIO_CARD}px; top: -1px; }}
QTabBar::tab {{ padding: 8px 16px; color: {t.muted}; background: transparent; border-bottom: 2px solid transparent; min-width: 72px; }}
QTabBar::tab:selected {{ color: {t.primary}; border-bottom: 2px solid {t.primary}; }}
QTabBar::tab:hover:!selected {{ color: {t.text}; background-color: {t.hover}; }}

/* ─── Sidebar / topo / status ──────────────────────── */
#sidebar {{ background-color: {t.surface}; border-right: 1px solid {t.border}; }}
#collapseButton {{ padding: 0; min-height: 0; font-size: 14px; }}
#sidebarNavItem {{
    background: transparent; border: none; border-left: 3px solid transparent;
    border-radius: 0; padding: 8px 16px; text-align: left; color: {t.muted};
    min-height: 40px;
}}
#sidebarNavItem:hover {{ background-color: {t.hover}; color: {t.text}; border-left-color: {t.border}; }}
#sidebarNavItem[active="true"] {{ background-color: {t.alpha('primary', 0.14)}; color: {t.primary}; border-left: 3px solid {t.primary}; font-weight: 600; }}
#topBar {{ background-color: {t.surface}; border-bottom: 1px solid {t.border}; }}
QStatusBar {{ background-color: {t.surface}; border-top: 1px solid {t.border}; color: {t.muted}; font-size: {META}px; }}

/* ─── Diversos ─────────────────────────────────────── */
QToolTip {{ background-color: {t.card}; color: {t.text}; border: 1px solid {t.border}; border-radius: 8px; padding: 6px 8px; font-size: {META}px; }}
QProgressBar {{ background-color: {t.card}; border: none; border-radius: 4px; height: 4px; text-align: center; font-size: 0px; }}
QProgressBar::chunk {{ background-color: {t.primary}; border-radius: 4px; }}
QCheckBox, QRadioButton {{ spacing: 8px; color: {t.text}; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid {t.border}; border-radius: 4px; background: {t.surface}; }}
QCheckBox::indicator:checked {{ background-color: {t.primary}; border-color: {t.primary}; }}
QSplitter::handle {{ background-color: {t.border}; width: 1px; }}
QMenuBar {{ background-color: {t.surface}; border-bottom: 1px solid {t.border}; }}
QMenu {{ background-color: {t.surface}; border: 1px solid {t.border}; border-radius: {RAIO_CARD}px; }}
QMenu::item {{ padding: 8px 16px; border-radius: {RAIO_BOTAO}px; }}
QMenu::item:selected {{ background-color: {t.hover}; }}

/* ─── Foco visível (sempre) ────────────────────────── */
*:focus {{ outline: 2px solid {t.primary}; outline-offset: -2px; }}
QPushButton:focus, QLineEdit:focus, QComboBox:focus, QCheckBox:focus,
QTableWidget:focus, QTableView:focus, QListWidget:focus {{ border: {foco}; }}
"""


def qss(tema: str = "dark") -> str:
    """Devolve a folha de estilos completa para ``dark`` ou ``light``."""
    return _bloco(Tokens(tema))


def aplicar(app: Any, tema: str = "dark") -> str:
    """Aplica o tema ao QApplication e devolve a folha aplicada.

    Reaplicar a mesma folha é evitado: em alguns builds do Qt isso invalida
    ponteiros de widgets já destruídos durante uma sessão longa de testes.
    """
    folha = qss(tema)
    if app is not None and hasattr(app, "setStyleSheet"):
        if getattr(app, "_nia_folha_atual", None) != folha:
            app.setStyleSheet(folha)
            app._nia_folha_atual = folha
    return folha
