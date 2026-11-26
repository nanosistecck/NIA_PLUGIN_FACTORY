# -*- coding: utf-8 -*-
"""Testes: resultados reais por execução e logs sanitizados."""
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QPlainTextEdit, QSplitter, QVBoxLayout, QWidget

from . import BasePage
from ..widgets import TableView, make_button


class TestsPage(BasePage):
    executar_solicitado = pyqtSignal()
    relatorio_solicitado = pyqtSignal(str)
    correcao_solicitada = pyqtSignal(str)

    def __init__(self, ctx, parent=None):
        self.b_executar = make_button("Executar", "primary",
                                      "Executar testes fora da thread da GUI")
        self.b_relatorio = make_button("Abrir relatório", "",
                                       "Selecione uma execução")
        self.b_correcao = make_button("Preparar correção", "",
                                      "Selecione uma execução com falhas")
        super().__init__(
            ctx, titulo="Testes", subtitulo="Execuções, resultados e logs sanitizados",
            acoes=[self.b_executar, self.b_relatorio, self.b_correcao],
            colunas=["Execução", "Aprovados", "Falhos", "Ignorados", "Físicos",
                     "Estado"], parent=parent,
        )
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Logs sanitizados pelo consumidor.")
        painel = QWidget()
        coluna = QVBoxLayout(painel)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.addWidget(self.log, 1)
        tabela_widget = self.conteudo.widget(3)
        self.conteudo.removeWidget(tabela_widget)
        divisor = QSplitter(Qt.Orientation.Vertical)
        divisor.addWidget(tabela_widget)
        divisor.addWidget(painel)
        divisor.setStretchFactor(0, 2)
        divisor.setStretchFactor(1, 1)
        self.conteudo.insertWidget(3, divisor)

        self.tabela.selecao_mudou.connect(self._ao_selecionar)
        self.b_executar.clicked.connect(self._executar)
        self.b_relatorio.clicked.connect(lambda: self._emitir(self.relatorio_solicitado))
        self.b_correcao.clicked.connect(lambda: self._emitir(self.correcacao_solicitada))
        self.acao_bloqueada(self.b_relatorio, "Selecione uma execução")
        self.acao_bloqueada(self.b_correcao, "Selecione uma execução com falhas")

    def _executar(self) -> None:
        self.conteudo.mostrar_carregando("Executando testes…")
        self.executar_solicitado.emit()

    def _id_execucao(self, linha: int) -> str:
        item = self.tabela.item(linha, 0) if linha >= 0 else None
        return item.text() if item else ""

    def _emitir(self, sinal) -> None:
        identificador = self._id_execucao(self.tabela.linha_atual())
        if identificador:
            sinal.emit(identificador)

    def _ao_selecionar(self, linha: int) -> None:
        valores = self.tabela.dados_linha(linha)
        if not valores:
            return
        self.acao_liberada(self.b_relatorio, "Abrir relatório da execução")
        if len(valores) > 2 and valores[2] not in ("0", "—", ""):
            self.acao_liberada(self.b_correcao, "Preparar correção das falhas")
        else:
            self.acao_bloqueada(self.b_correcao, "Nenhuma falha nesta execução")

    def apresentar(self, dados: Any) -> None:
        if not isinstance(dados, dict) or not dados:
            super().apresentar(dados)
            return
        self.tabela.definir_linhas(dados.get("resultados") or [])
        self.log.setPlainText("\n".join(str(x) for x in dados.get("logs") or []))
        self.conteudo.mostrar_dados()
