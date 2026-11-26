# -*- coding: utf-8 -*-
"""Repositórios: origem, revisão fixada e projetos associados."""
from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QLineEdit

from . import BasePage
from ..widgets import make_button


class RepositoriesPage(BasePage):
    importar_solicitado = pyqtSignal(str)
    fetch_solicitado = pyqtSignal(str)
    comparar_solicitado = pyqtSignal(str)
    abrir_solicitado = pyqtSignal(str)
    limpar_solicitado = pyqtSignal()

    def __init__(self, ctx, parent=None):
        self.b_importar = make_button("Importar", "primary",
                                      "Importar repositório local ou URL HTTPS")
        self.b_fetch = make_button("Fetch", "", "Selecione um repositório")
        self.b_comparar = make_button("Comparar", "", "Selecione um repositório")
        self.b_abrir = make_button("Abrir", "", "Selecione um repositório")
        self.b_limpar = make_button("Limpar não utilizados", "",
                                    "Remove somente repositórios sem projetos")
        super().__init__(
            ctx, titulo="Repositórios", subtitulo="Fontes importadas e revisões fixadas",
            acoes=[self.b_importar, self.b_fetch, self.b_comparar, self.b_abrir,
                   self.b_limpar],
            colunas=["Origem", "Revisão fixada", "Última conhecida", "Tamanho",
                     "Projetos"], parent=parent,
        )
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar repositórios (Ctrl+F)")
        self.filtro.textChanged.connect(self._filtrar)
        self.layout().insertWidget(1, self.filtro)

        self.tabela.selecao_mudou.connect(self._ao_selecionar)
        for botao, sinal in (
            (self.b_fetch, self.fetch_solicitado),
            (self.b_comparar, self.comparar_solicitado),
            (self.b_abrir, self.abrir_solicitado),
        ):
            botao.clicked.connect(lambda _c, s=sinal: self._emitir(s))
            self.acao_bloqueada(botao, "Selecione um repositório na tabela")
        self.b_importar.clicked.connect(self._importar)
        self.b_limpar.clicked.connect(self.limpar_solicitado)
        self.acao_bloqueada(self.b_limpar,
                            "Nenhum repositório não utilizado identificado")

    def _origem(self, linha: int) -> str:
        item = self.tabela.item(linha, 0) if linha >= 0 else None
        return item.text() if item else ""

    def _emitir(self, sinal) -> None:
        origem = self._origem(self.tabela.linha_atual())
        if origem:
            sinal.emit(origem)

    def _importar(self) -> None:
        self.conteudo.mostrar_carregando("Importando repositório…")
        self.importar_solicitado.emit(self.filtro.text().strip())

    def _ao_selecionar(self, linha: int) -> None:
        if self._origem(linha):
            for botao in (self.b_fetch, self.b_comparar, self.b_abrir):
                self.acao_liberada(botao, "Ação sobre o repositório selecionado")

    def _filtrar(self, texto: str) -> None:
        for linha in range(self.tabela.rowCount()):
            valores = " ".join(self.tabela.dados_linha(linha)).casefold()
            self.tabela.setRowHidden(linha, bool(texto) and texto.casefold() not in valores)
