# -*- coding: utf-8 -*-
"""Atualizações: NIA, upstream e dependências (consultar, não aplicar)."""
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from . import BasePage
from ..widgets import TableView, make_button


class UpdatesPage(BasePage):
    consultar_solicitado = pyqtSignal()
    staging_solicitado = pyqtSignal(str)
    correcao_solicitada = pyqtSignal(str)

    def __init__(self, ctx, parent=None):
        self.b_consultar = make_button("Consultar", "primary",
                                       "Verificar NIA, upstream e dependências")
        self.b_staging = make_button("Preparar staging", "",
                                     "Selecione uma mudança")
        self.b_correcao = make_button("Enfileirar correção", "",
                                      "Selecione uma mudança com impacto")
        super().__init__(
            ctx, titulo="Atualizações", subtitulo="Mudanças detectadas e impacto",
            acoes=[self.b_consultar, self.b_staging, self.b_correcao], parent=parent,
        )

        self.abas = QTabWidget()
        self.tabelas: dict[str, TableView] = {}
        for titulo, chave in (("NIA", "nia"), ("Upstream", "upstream"),
                              ("Dependências", "dependencias")):
            tabela = TableView(["Item", "Versão", "Impacto", "Diff", "Estado"])
            self.tabelas[chave] = tabela
            self.abas.addTab(tabela, titulo)
        painel = QWidget()
        coluna = QVBoxLayout(painel)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.addWidget(self.abas)
        antigo = self.conteudo.widget(3)
        if antigo is not None:
            self.conteudo.removeWidget(antigo)
            antigo.deleteLater()
        self.conteudo.insertWidget(3, painel)
        self.conteudo.vista = painel

        self.b_consultar.clicked.connect(self._consultar)
        self.b_staging.clicked.connect(lambda: self._emitir(self.staging_solicitado))
        self.b_correcao.clicked.connect(lambda: self._emitir(self.correcacao_solicitada))
        self.acao_bloqueada(self.b_staging, "Selecione uma mudança")
        self.acao_bloqueada(self.b_correcao, "Selecione uma mudança com impacto")
        self.abas.currentChanged.connect(self._ao_mudar_aba)

    def _consulta_atual(self) -> TableView:
        chave = ("nia", "upstream", "dependencias")[
            max(0, min(2, self.abas.currentIndex()))]
        return self.tabelas[chave]

    def _consultar(self) -> None:
        self.conteudo.mostrar_carregando("Consultando atualizações…")
        self.consultar_solicitado.emit()

    def _emitir(self, sinal) -> None:
        tabela = self._consulta_atual()
        linha = tabela.linha_atual()
        if linha >= 0 and tabela.item(linha, 0):
            sinal.emit(tabela.item(linha, 0).text())

    def _ao_mudar_aba(self, _indice: int) -> None:
        tabela = self._consulta_atual()
        if tabela.rowCount():
            self.acao_liberada(self.b_staging, "Preparar mudança em staging")
            self.acao_liberada(self.b_correcao, "Enfileirar correção da mudança")
        else:
            self.acao_bloqueada(self.b_staging, "Selecione uma mudança")
            self.acao_bloqueada(self.b_correcao, "Selecione uma mudança com impacto")

    def apresentar(self, dados: Any) -> None:
        if not isinstance(dados, dict) or not dados:
            super().apresentar(dados)
            self._ao_mudar_aba(self.abas.currentIndex())
            return
        for chave, tabela in self.tabelas.items():
            tabela.definir_linhas(dados.get(chave) or [])
        self.conteudo.mostrar_dados()
        self._ao_mudar_aba(self.abas.currentIndex())
