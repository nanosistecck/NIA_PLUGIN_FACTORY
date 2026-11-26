# -*- coding: utf-8 -*-
"""Compatibilidade: matriz SDK/revisão e impactos."""
from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QLineEdit

from . import BasePage
from ..widgets import make_button


class CompatibilityPage(BasePage):
    testar_afetados_solicitado = pyqtSignal(list)
    testar_todos_solicitado = pyqtSignal()
    manutencao_solicitada = pyqtSignal(list)

    def __init__(self, ctx, parent=None):
        self.b_afetados = make_button("Testar afetados", "primary",
                                      "Selecione ao menos um plugin afetado")
        self.b_todos = make_button("Testar todos", "", "Testar toda a matriz")
        self.b_manutencao = make_button("Criar manutenção", "",
                                        "Selecione ao menos um plugin afetado")
        super().__init__(
            ctx, titulo="Compatibilidade",
            subtitulo="Matriz por SDK e revisão, mudanças e impactos",
            acoes=[self.b_afetados, self.b_todos, self.b_manutencao],
            colunas=["Plugin", "SDK", "Revisão", "Estado", "Impacto"], parent=parent,
        )
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar matriz (Ctrl+F)")
        self.filtro.textChanged.connect(self._filtrar)
        self.layout().insertWidget(1, self.filtro)

        self.tabela.selecao_mudou.connect(self._ao_selecionar)
        self.b_afetados.clicked.connect(lambda: self.testar_afetados_solicitado.emit(
            self._selecionados()))
        self.b_todos.clicked.connect(self.testar_todos_solicitado)
        self.b_manutencao.clicked.connect(lambda: self.manutencao_solicitada.emit(
            self._selecionados()))
        self.acao_bloqueada(self.b_afetados, "Selecione ao menos um plugin afetado")
        self.acao_liberada(self.b_todos, "Testar toda a matriz de compatibilidade")
        self.acao_bloqueada(self.b_manutencao, "Selecione ao menos um plugin afetado")

    def _selecionados(self) -> list[str]:
        return [self.tabela.item(i, 0).text()
                for i in range(self.tabela.rowCount())
                if self.tabela.item(i, 0) is not None and self.tabela.isCellSelected(i, 0)]

    def _ao_selecionar(self, _linha: int) -> None:
        if self._selecionados():
            for botao in (self.b_afetados, self.b_manutencao):
                self.acao_liberada(botao, "Ação sobre os itens selecionados")
        else:
            for botao in (self.b_afetados, self.b_manutencao):
                self.acao_bloqueada(botao, "Selecione ao menos um plugin afetado")

    def _filtrar(self, texto: str) -> None:
        for linha in range(self.tabela.rowCount()):
            valores = " ".join(self.tabela.dados_linha(linha)).casefold()
            self.tabela.setRowHidden(linha, bool(texto) and texto.casefold() not in valores)
