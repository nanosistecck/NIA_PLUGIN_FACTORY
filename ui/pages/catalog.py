# -*- coding: utf-8 -*-
"""Catálogo: cards de plugins reais, filtro e detalhes."""
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QGridLayout, QLabel, QLineEdit, QScrollArea, QVBoxLayout, QWidget,
)

from . import BasePage
from ..widgets import StatusChip, make_button


class CatalogPage(BasePage):
    detalhes_solicitados = pyqtSignal(str)
    exportar_solicitado = pyqtSignal(str)
    instalar_solicitado = pyqtSignal(str)

    def __init__(self, ctx, parent=None):
        self.b_detalhes = make_button("Detalhes", "primary", "Selecione um plugin")
        self.b_exportar = make_button("Exportar", "", "Selecione um plugin")
        super().__init__(
            ctx, titulo="Catálogo", subtitulo="Plugins instalados e disponíveis",
            acoes=[self.b_detalhes, self.b_exportar], parent=parent,
        )
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar catálogo (Ctrl+F)")
        self.filtro.textChanged.connect(self._filtrar)
        self.layout().insertWidget(1, self.filtro)

        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.grade_widget = QWidget()
        self.grade = QGridLayout(self.grade_widget)
        self.grade.setSpacing(12)
        self.area.setWidget(self.grade_widget)
        painel = QWidget()
        coluna = QVBoxLayout(painel)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.addWidget(self.area)
        antigo = self.conteudo.widget(3)
        if antigo is not None:
            self.conteudo.removeWidget(antigo)
            antigo.deleteLater()
        self.conteudo.insertWidget(3, painel)
        self.conteudo.vista = painel

        self._cards: list[tuple[str, QWidget]] = []
        self._atual = ""
        self.b_detalhes.clicked.connect(lambda: self.detalhes_solicitados.emit(self._atual))
        self.b_exportar.clicked.connect(lambda: self.exportar_solicitado.emit(self._atual))
        self.acao_bloqueada(self.b_detalhes, "Selecione um plugin no catálogo")
        self.acao_bloqueada(self.b_exportar, "Selecione um plugin no catálogo")

    def _card(self, dados: dict) -> QWidget:
        cartao = QWidget()
        cartao.setProperty("class", "card")
        cartao.setObjectName("catalogCard")
        layout = QVBoxLayout(cartao)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)
        nome = str(dados.get("nome") or dados.get("id") or "—")
        titulo = QLabel(nome)
        titulo.setProperty("class", "subtitulo")
        versao = QLabel(f"v{dados.get('versao', '—')}")
        versao.setProperty("class", "meta")
        descricao = QLabel(str(dados.get("descricao") or ""))
        descricao.setProperty("class", "meta")
        descricao.setWordWrap(True)
        chip = StatusChip(str(dados.get("compatibilidade") or "—"),
                          str(dados.get("tom", "neutro")))
        layout.addWidget(titulo)
        layout.addWidget(versao)
        layout.addWidget(descricao)
        layout.addWidget(chip)
        cartao.mousePressEvent = lambda _e, n=nome: self._selecionar(n)
        return cartao

    def _selecionar(self, nome: str) -> None:
        self._atual = nome
        self.acao_liberada(self.b_detalhes, f"Ver detalhes de {nome}")
        self.acao_liberada(self.b_exportar, f"Exportar {nome}")

    def _filtrar(self, texto: str) -> None:
        for nome, cartao in self._cards:
            cartao.setVisible(not texto or texto.casefold() in nome.casefold())

    def apresentar(self, dados: Any) -> None:
        itens = dados.get("plugins") or [] if isinstance(dados, dict) else (
            list(dados) if isinstance(dados, (list, tuple)) else [])
        if not itens:
            self.conteudo.mostrar_vazio("Nenhum plugin no catálogo",
                                        "Instale um build para popular o catálogo.")
            return
        while self.grade.count():
            filho = self.grade.takeAt(0).widget()
            if filho is not None:
                filho.deleteLater()
        self._cards = []
        for indice, item in enumerate(itens):
            dados_item = item if isinstance(item, dict) else {"nome": str(item)}
            cartao = self._card(dados_item)
            self.grade.addWidget(cartao, indice // 3, indice % 3)
            self._cards.append((str(dados_item.get("nome") or dados_item.get("id") or "—"), cartao))
        self._filtrar(self.filtro.text())
        self.conteudo.mostrar_dados()
