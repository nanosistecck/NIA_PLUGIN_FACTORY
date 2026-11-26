# -*- coding: utf-8 -*-
"""Janela principal da NIA Plugin Factory.

Shell: topo 56px, sidebar recolhível 224/64px, QStackedWidget lazy e status.
Nenhuma operação de I/O é executada aqui: páginas emitem sinais e o
ctx/consumidor conecta a execução fora da thread da GUI.
"""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

from PyQt6.QtCore import (
    QByteArray, QEvent, QObject, QSettings, Qt, pyqtSignal,
)
from PyQt6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QMainWindow, QStackedWidget, QVBoxLayout, QWidget,
)

from .pages import NOMES_PAGINAS
from .themes import TEMAS, aplicar
from .widgets import CollapsibleSidebar, HeaderBar, make_button

__all__ = ["MainWindow", "OperacaoAssincrona"]

TITULO_APP = "NIA Plugin Factory"
LARGURA_INICIAL = 1440
ALTURA_INICIAL = 900
MENOR_LARGURA = 960
MENOR_ALTURA = 600
LIMITE_SIDEBAR = 1280
# Configuração dentro da Factory (nenhum arquivo do usuário é tocado).
_CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "ui.ini"


class OperacaoAssincrona(QObject):
    """Contrato de uma operação longa.

    A UI apenas emite/escuta sinais: quem injeta ``ctx`` executa a operação em
    ``QThreadPool``/``QProcess`` e conecta ``concluida``/``falhou``. Nenhum
    callable é invocado por esta classe.
    """

    iniciada = pyqtSignal(str)
    progresso = pyqtSignal(int)
    concluida = pyqtSignal(str, object)
    falhou = pyqtSignal(str, str)
    cancelada = pyqtSignal(str)

    def __init__(self, nome: str, parent: QObject | None = None):
        super().__init__(parent)
        self.nome = nome

    def iniciar(self, *_args: Any, **_kwargs: Any) -> None:
        """Avisa que a operação deve ser iniciada pelo consumidor."""
        self.iniciada.emit(self.nome)

    def adiantar(self, percentual: int) -> None:
        self.progresso.emit(max(0, min(100, int(percentual))))

    def terminar(self, resultado: Any) -> None:
        self.concluida.emit(self.nome, resultado)

    def falhar(self, mensagem: str) -> None:
        self.falhou.emit(self.nome, mensagem)

    def cancelar(self) -> None:
        self.cancelada.emit(self.nome)


class MainWindow(QMainWindow):
    """Shell da aplicação com navegação, temas e atalhos."""

    tema_mudou = pyqtSignal(str)
    pagina_mudou = pyqtSignal(str)
    carregamento_solicitado = pyqtSignal(str, object)
    busca_mudou = pyqtSignal(str)
    busca_limpa = pyqtSignal()

    def __init__(self, ctx: Any, parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle(TITULO_APP)
        self.setMinimumSize(MENOR_LARGURA, MENOR_ALTURA)
        self._config = QSettings(str(_CONFIG_PATH), QSettings.Format.IniFormat)
        self._paginas: dict[str, QWidget] = {}
        self._operacoes: dict[str, OperacaoAssincrona] = {}
        self._chave_atual = ""
        self._auto_colapsado = False
        self._tema = self._tema_inicial()

        central = QWidget(self)
        central.setObjectName("appCanvas")
        self.setCentralWidget(central)
        raiz = QVBoxLayout(central)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        self.topo = HeaderBar(
            TITULO_APP, subtitulo="Fábrica de plugins · somente leitura da NIA",
            mostrar_busca=True, parent=self,
        )
        self.botao_tema = make_button("◐", "ghost", "Alternar tema claro/escuro")
        self.botao_tema.setFixedWidth(36)
        self.botao_tema.clicked.connect(self.alternar_tema)
        self.botao_menu = make_button("☰", "ghost", "Recolher/expandir menu lateral")
        self.botao_menu.setFixedWidth(36)
        self.topo.adicionar_acao(self.botao_tema)
        self.topo.adicionar_acao(self.botao_menu)
        self.topo.busca_mudou.connect(self.busca_mudou)
        self.topo.busca_limpa.connect(self.busca_limpa)
        self.topo.busca.installEventFilter(self)
        raiz.addWidget(self.topo)

        corpo = QHBoxLayout()
        corpo.setContentsMargins(0, 0, 0, 0)
        corpo.setSpacing(0)
        itens = [{"chave": c, "titulo": titulo, "icone": icone,
                  "tooltip": titulo}
                 for c, _m, _cl, titulo, icone in NOMES_PAGINAS]
        self.sidebar = CollapsibleSidebar(itens, parent=central)
        self.sidebar.pagina_solicitada.connect(self.ir_para)
        self.botao_menu.clicked.connect(self._colapso_manual)
        self.botao_menu.clicked.connect(self.sidebar.alternar)
        self.sidebar.botao_recolher.clicked.connect(self._colapso_manual)
        corpo.addWidget(self.sidebar)

        self.stack = QStackedWidget(central)
        self.stack.setObjectName("pageStack")
        corpo.addWidget(self.stack, 1)
        raiz.addLayout(corpo, 1)

        self.statusBar().setFixedHeight(28)
        self.statusBar().showMessage("Pronto")

        self.tema_atajo = QShortcut(QKeySequence("Ctrl+F"), self)
        self.tema_atajo.setContext(Qt.ShortcutContext.WindowShortcut)
        self.tema_atajo.activated.connect(self._focar_busca)
        self.esc_atajo = QShortcut(QKeySequence("Escape"), self)
        self.esc_atajo.setContext(Qt.ShortcutContext.WindowShortcut)
        self.esc_atajo.activated.connect(self._escape)

        aplicar(QApplication.instance(), self._tema)
        self._restaurar_geometria()
        self.ir_para("dashboard")

    # ------------------------------------------------------------------
    # Tema e geometria
    # ------------------------------------------------------------------
    def _tema_inicial(self) -> str:
        salvo = self._config.value("theme")
        if isinstance(salvo, str) and salvo in TEMAS:
            return salvo
        fonte = self.ctx.settings if hasattr(self.ctx, "settings") else None
        tema = getattr(fonte, "theme", None)
        if isinstance(tema, str) and tema in TEMAS:
            return tema
        if getattr(self.ctx, "theme", None) in TEMAS:
            return str(self.ctx.theme)
        return "dark"

    @property
    def tema(self) -> str:
        return self._tema

    def definir_tema(self, tema: str) -> None:
        if tema not in TEMAS:
            return
        self._tema = tema
        aplicar(QApplication.instance(), tema)
        self._config.setValue("theme", tema)
        self.statusBar().showMessage(f"Tema: {tema}")
        self.tema_mudou.emit(tema)

    def alternar_tema(self) -> None:
        self.definir_tema("light" if self._tema == "dark" else "dark")

    def _restaurar_geometria(self) -> None:
        tela = QApplication.primaryScreen()
        util = tela.availableGeometry() if tela is not None else None
        largura = min(LARGURA_INICIAL, util.width() if util else LARGURA_INICIAL)
        altura = min(ALTURA_INICIAL, util.height() if util else ALTURA_INICIAL)
        self.resize(largura, altura)
        valor = self._config.value("geometry")
        if isinstance(valor, QByteArray) and not valor.isEmpty():
            self.restoreGeometry(valor)
            if util is not None:
                geometry = self.geometry().intersected(util)
                if geometry.isValid() and not geometry.isEmpty():
                    self.setGeometry(geometry)

    def _colapso_manual(self) -> None:
        self._auto_colapsado = False

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        if not hasattr(self, "sidebar"):
            return
        if self.width() < LIMITE_SIDEBAR and not self.sidebar.colapsado:
            self._auto_colapsado = True
            self.sidebar.colapsar(True)
        elif self.width() >= LIMITE_SIDEBAR and self._auto_colapsado \
                and self.sidebar.colapsado:
            self._auto_colapsado = False
            self.sidebar.colapsar(False)

    def closeEvent(self, evento: QCloseEvent) -> None:
        self._config.setValue("geometry", self.saveGeometry())
        self._config.sync()
        # Libera páginas lazy antes que o QApplication reaplique stylesheets.
        for pagina in getattr(self, "_paginas", {}).values():
            pagina.setParent(None)
            pagina.deleteLater()
        self._paginas.clear()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        super().closeEvent(evento)

    # ------------------------------------------------------------------
    # Navegação
    # ------------------------------------------------------------------
    def _carregar_pagina(self, chave: str) -> QWidget | None:
        if chave in self._paginas:
            return self._paginas[chave]
        item = next((x for x in NOMES_PAGINAS if x[0] == chave), None)
        if item is None:
            return None
        _chave, modulo, classe, _titulo, _icone = item
        pacote = importlib.import_module(f"ui.pages.{modulo}")
        pagina = getattr(pacote, classe)(self.ctx, parent=self.stack)
        if hasattr(pagina, "carregar_solicitado"):
            pagina.carregar_solicitado.connect(
                lambda p=pagina, c=chave: self.carregamento_solicitado.emit(c, p))
        if hasattr(pagina, "conteudo"):
            pagina.conteudo.tentar_novamente.connect(pagina.recarregar)
        self.stack.addWidget(pagina)
        self._paginas[chave] = pagina
        return pagina

    def ir_para(self, chave: str) -> None:
        pagina = self._carregar_pagina(chave)
        if pagina is None:
            return
        self.stack.setCurrentWidget(pagina)
        self._chave_atual = chave
        self.sidebar.definir_ativa(chave)
        self.statusBar().showMessage(f"{chave} · pronto")
        self.pagina_mudou.emit(chave)

    @property
    def chave_atual(self) -> str:
        return self._chave_atual

    @property
    def pagina_atual(self) -> QWidget | None:
        return self.stack.currentWidget()

    def pagina(self, chave: str) -> QWidget | None:
        return self._paginas.get(chave)

    def recarregar(self) -> None:
        pagina = self.pagina_atual
        if pagina is not None and hasattr(pagina, "recarregar"):
            pagina.recarregar()

    # ------------------------------------------------------------------
    # Atalhos e operações
    # ------------------------------------------------------------------
    def _focar_busca(self) -> None:
        self.topo.focar_busca()

    def _escape(self) -> None:
        self.topo.limpar_busca()
        pagina = self.pagina_atual
        if pagina is not None and hasattr(pagina, "setFocus"):
            pagina.setFocus()

    def eventFilter(self, objeto: QObject, evento: QEvent) -> bool:
        if objeto is self.topo.busca and evento.type() == QEvent.Type.KeyPress \
                and evento.key() == Qt.Key.Key_Escape:
            self._escape()
            return True
        return super().eventFilter(objeto, evento)

    def operacao(self, nome: str) -> OperacaoAssincrona:
        if nome not in self._operacoes:
            self._operacoes[nome] = OperacaoAssincrona(nome, self)
        return self._operacoes[nome]
