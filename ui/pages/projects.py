# -*- coding: utf-8 -*-
"""Projetos: busca, tabela e detalhes em abas (dados injetados)."""
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QLabel, QLineEdit, QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

from . import BasePage
from ..widgets import make_button

_ABAS = ["Resumo", "Análise", "Capacidades", "Plano", "Código", "Sessões",
         "Testes", "Builds", "Compatibilidade", "Histórico"]


class ProjectsPage(BasePage):
    desenvolver_solicitado = pyqtSignal(str)
    continuar_solicitado = pyqtSignal(str)
    testar_solicitado = pyqtSignal(str)
    gerar_solicitado = pyqtSignal(str)
    instalar_solicitado = pyqtSignal(str)

    def __init__(self, ctx, parent=None):
        self.b_desenvolver = make_button("Desenvolver", "primary",
                                         "Selecione um projeto")
        self.b_continuar = make_button("Continuar", "", "Selecione um projeto")
        self.b_testar = make_button("Testar", "", "Selecione um projeto")
        self.b_gerar = make_button("Gerar build", "", "Selecione um projeto")
        self.b_instalar = make_button("Instalar experimental", "",
                                      "Selecione um build aprovado")
        super().__init__(
            ctx, titulo="Projetos", subtitulo="Projetos e fases de desenvolvimento",
            acoes=[self.b_desenvolver, self.b_continuar, self.b_testar,
                   self.b_gerar, self.b_instalar],
            colunas=["Projeto", "Estado", "Fase", "Atualizado"], parent=parent,
        )

        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar projetos (Ctrl+F)")
        self.filtro.setClearButtonEnabled(True)
        self.filtro.textChanged.connect(self._filtrar)
        self.layout().insertWidget(1, self.filtro)

        self.detalhes = QTabWidget()
        for nome in _ABAS:
            rotulo = QLabel("Sem dados carregados para esta aba.")
            rotulo.setProperty("class", "meta")
            rotulo.setAlignment(Qt.AlignmentFlag.AlignTop)
            self.detalhes.addTab(rotulo, nome)
        painel = QWidget()
        coluna = QVBoxLayout(painel)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.addWidget(self.detalhes)
        tabela_widget = self.conteudo.widget(3)
        self.conteudo.removeWidget(tabela_widget)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.addWidget(tabela_widget)
        divisor.addWidget(painel)
        divisor.setStretchFactor(0, 2)
        divisor.setStretchFactor(1, 1)
        self.conteudo.insertWidget(3, divisor)

        self.tabela.selecao_mudou.connect(self._ao_selecionar)
        self.tabela.linha_ativada.connect(self.continuar_solicitado.emit)
        self.tabela.linha_ativada.connect(self._emitir_id)
        for botao, sinal in (
            (self.b_desenvolver, self.desenvolver_solicitado),
            (self.b_continuar, self.continuar_solicitado),
            (self.b_testar, self.testar_solicitado),
            (self.b_gerar, self.gerar_solicitado),
            (self.b_instalar, self.instalar_solicitado),
        ):
            botao.clicked.connect(lambda _c, s=sinal: self._emitir_id(s))
            self.acao_bloqueada(botao, "Selecione um projeto na tabela")

    def _emitir_id(self, sinal=None) -> None:
        linha = self.tabela.linha_atual()
        if linha < 0:
            return
        item = self.tabela.item(linha, 0)
        alvo = sinal if sinal is not None else self.continuar_solicitado
        alvo.emit(item.text() if item else "")

    def _ao_selecionar(self, _linha: int) -> None:
        for botao in (self.b_desenvolver, self.b_continuar, self.b_testar,
                      self.b_gerar):
            self.acao_liberada(botao, "Ação sobre o projeto selecionado")
        self.acao_bloqueada(self.b_instalar,
                            "Instalação exige um build aprovado")

    def _filtrar(self, texto: str) -> None:
        for linha in range(self.tabela.rowCount()):
            item = self.tabela.item(linha, 0)
            visivel = not texto or (item is not None and
                                    texto.casefold() in item.text().casefold())
            self.tabela.setRowHidden(linha, not visivel)

    def apresentar(self, dados: Any) -> None:
        super().apresentar(dados)
        self._ao_selecionar(self.tabela.linha_atual()) if self.tabela.rowCount() else None
