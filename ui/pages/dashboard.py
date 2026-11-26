# -*- coding: utf-8 -*-
"""Visão geral: KPIs reais, projetos recentes, sessão e alertas."""
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QGridLayout, QLabel, QSplitter, QVBoxLayout, QWidget

from . import BasePage
from ..widgets import StatCard, StatusChip, TableView, make_button


class DashboardPage(BasePage):
    novo_plugin_solicitado = pyqtSignal()
    projeto_aberto = pyqtSignal(str)
    sessao_aberta = pyqtSignal(str)
    alertas_abertos = pyqtSignal()

    def __init__(self, ctx, parent=None):
        self.b_novo = make_button("Novo plugin", "primary",
                                  "Criar um novo projeto de plugin")
        self.b_projeto = make_button("Abrir projeto", "",
                                     "Selecione um projeto na lista recente")
        self.b_sessao = make_button("Abrir sessão", "",
                                    "Nenhuma sessão ativa carregada")
        self.b_alertas = make_button("Ver alertas", "",
                                     "Nenhum alerta registrado")
        super().__init__(
            ctx, titulo="Visão geral", subtitulo="Indicadores reais do ambiente",
            acoes=[self.b_novo, self.b_projeto, self.b_sessao, self.b_alertas],
            parent=parent,
        )
        self.b_novo.clicked.connect(self.novo_plugin_solicitado)
        self.b_projeto.clicked.connect(self._abrir_projeto)
        self.b_sessao.clicked.connect(self._abrir_sessao)
        self.b_alertas.clicked.connect(self.alertas_abertos)

        painel = QWidget(self)
        layout = QVBoxLayout(painel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        self.grade_kpis = QGridLayout()
        self.grade_kpis.setSpacing(12)
        self.kpis = [
            StatCard("Projetos ativos"),
            StatCard("Builds aprovados"),
            StatCard("Alertas"),
            StatCard("Sessões ativas"),
        ]
        self._colunas_kpis = 0
        self._organizar_kpis(1440)
        layout.addLayout(self.grade_kpis)

        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.tabela_recentes = TableView(["Projeto", "Estado", "Fase"])
        self.tabela_recentes.selecao_mudou.connect(self._ao_selecionar)
        divisor.addWidget(self.tabela_recentes)

        detalhe = QWidget()
        coluna = QVBoxLayout(detalhe)
        coluna.setContentsMargins(16, 0, 0, 0)
        coluna.setSpacing(8)
        titulo = QLabel("Sessão e alertas")
        titulo.setProperty("class", "subtitulo")
        self.rotulo_sessao = QLabel("Nenhuma sessão carregada")
        self.rotulo_sessao.setProperty("class", "meta")
        self.rotulo_sessao.setWordWrap(True)
        self.chip_alertas = StatusChip("0 alertas", "neutro")
        coluna.addWidget(titulo)
        coluna.addWidget(self.rotulo_sessao)
        coluna.addWidget(self.chip_alertas)
        coluna.addStretch(1)
        divisor.addWidget(detalhe)
        divisor.setStretchFactor(0, 2)
        divisor.setStretchFactor(1, 1)
        layout.addWidget(divisor, 1)

        antigo = self.conteudo.widget(3)
        if antigo is not None:
            self.conteudo.removeWidget(antigo)
            antigo.deleteLater()
        self.conteudo.insertWidget(3, painel)
        self.conteudo.vista = painel
        self._atualizar_acoes(None, [])

    def _organizar_kpis(self, largura: int) -> None:
        colunas = 2 if largura < 1100 else 4
        if colunas == self._colunas_kpis:
            return
        while self.grade_kpis.count():
            item = self.grade_kpis.takeAt(0)
            if item.widget() is None:
                continue
        for indice, cartao in enumerate(self.kpis):
            self.grade_kpis.addWidget(cartao, indice // colunas, indice % colunas)
        self._colunas_kpis = colunas

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self._organizar_kpis(evento.size().width())

    def recarregar(self) -> None:
        for cartao in self.kpis:
            cartao.set_valor(None)
        super().recarregar()

    def apresentar(self, dados: Any) -> None:
        if not isinstance(dados, dict):
            super().apresentar(dados)
            return
        kpis = dados.get("kpis") or {}
        for cartao, chave in zip(self.kpis,
                                 ("projetos", "builds", "alertas", "sessoes")):
            cartao.set_valor(kpis.get(chave))
        self.tabela_recentes.definir_linhas(dados.get("projetos_recentes") or [])
        alertas = dados.get("alertas") or []
        sessao = dados.get("sessao") or {}
        self.rotulo_sessao.setText(
            sessao.get("estado") or "Nenhuma sessão carregada")
        self.chip_alertas.set_texto(f"{len(alertas)} alertas")
        self.chip_alertas.set_tom("erro" if alertas else "sucesso")
        self.conteudo.mostrar_dados()
        self._atualizar_acoes(sessao, alertas)

    def _ao_selecionar(self, _linha: int) -> None:
        self.acao_liberada(self.b_projeto, "Abrir o projeto selecionado")

    def _abrir_projeto(self) -> None:
        linha = self.tabela_recentes.linha_atual()
        if linha >= 0:
            self.projeto_aberto.emit(self.tabela_recentes.item(linha, 0).text())

    def _abrir_sessao(self) -> None:
        self.sessao_aberta.emit(self.rotulo_sessao.toolTip() or "sessao")

    def _atualizar_acoes(self, sessao: Any, alertas: list) -> None:
        if self.tabela_recentes.rowCount() == 0:
            self.acao_bloqueada(self.b_projeto,
                                "Selecione um projeto na lista recente")
        else:
            self.acao_liberada(self.b_projeto, "Abrir o projeto selecionado")
        if sessao and sessao.get("id"):
            self.acao_liberada(self.b_sessao, "Abrir a sessão ativa")
            self.rotulo_sessao.setToolTip(str(sessao["id"]))
        else:
            self.acao_bloqueada(self.b_sessao, "Nenhuma sessão ativa carregada")
        if alertas:
            self.acao_liberada(self.b_alertas, "Ver alertas registrados")
        else:
            self.acao_bloqueada(self.b_alertas, "Nenhum alerta registrado")
