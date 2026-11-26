# -*- coding: utf-8 -*-
"""Histórico: linha do tempo de decisões, sessões, checkpoints e versões."""
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from . import BasePage
from ..widgets import make_button


class HistoryPage(BasePage):
    comparar_solicitado = pyqtSignal(list)
    restaurar_solicitado = pyqtSignal(str)
    continuar_solicitado = pyqtSignal(str)

    def __init__(self, ctx, parent=None):
        self.b_comparar = make_button("Comparar", "primary",
                                      "Selecione dois registros")
        self.b_restaurar = make_button("Restaurar em staging", "",
                                       "Selecione uma versão registrada")
        self.b_continuar = make_button("Continuar", "", "Selecione um checkpoint")
        super().__init__(
            ctx, titulo="Histórico", subtitulo="Decisões, sessões, checkpoints e versões",
            acoes=[self.b_comparar, self.b_restaurar, self.b_continuar], parent=parent,
        )
        self.lista = QListWidget()
        painel = QWidget()
        coluna = QVBoxLayout(painel)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.addWidget(self.lista)
        antigo = self.conteudo.widget(3)
        if antigo is not None:
            self.conteudo.removeWidget(antigo)
            antigo.deleteLater()
        self.conteudo.insertWidget(3, painel)
        self.conteudo.vista = painel

        self.lista.itemSelectionChanged.connect(self._ao_selecionar)
        self.b_comparar.clicked.connect(lambda: self.comparar_solicitado.emit(
            self._selecionados()))
        self.b_restaurar.clicked.connect(lambda: self._emitir(self.restaurar_solicitado))
        self.b_continuar.clicked.connect(lambda: self._emitir(self.continuar_solicitado))
        self.acao_bloqueada(self.b_comparar, "Selecione dois registros")
        self.acao_bloqueada(self.b_restaurar, "Selecione uma versão registrada")
        self.acao_bloqueada(self.b_continuar, "Selecione um checkpoint")

    def _selecionados(self) -> list[str]:
        return [item.data(Qt.ItemDataRole.UserRole) or item.text()
                for item in self.lista.selectedItems()]

    def _emitir(self, sinal) -> None:
        itens = self.lista.selectedItems()
        if itens:
            sinal.emit(itens[0].data(Qt.ItemDataRole.UserRole) or itens[0].text())

    def _ao_selecionar(self) -> None:
        selecionados = self._selecionados()
        if len(selecionados) >= 2:
            self.acao_liberada(self.b_comparar, "Comparar os dois registros")
        else:
            self.acao_bloqueada(self.b_comparar, "Selecione dois registros")
        if selecionados:
            self.acao_liberada(self.b_restaurar, "Restaurar versão em staging")
            self.acao_liberada(self.b_continuar, "Continuar a partir do checkpoint")
        else:
            self.acao_bloqueada(self.b_restaurar, "Selecione uma versão registrada")
            self.acao_bloqueada(self.b_continuar, "Selecione um checkpoint")

    def apresentar(self, dados: Any) -> None:
        itens = dados.get("eventos") or dados.get("registros") or [] \
            if isinstance(dados, dict) else (list(dados) if isinstance(dados, (list, tuple)) else [])
        if not itens:
            self.conteudo.mostrar_vazio("Nenhum evento registrado",
                                        "O histórico é preenchido por eventos reais.")
            return
        self.lista.clear()
        for item in itens:
            registro = item if isinstance(item, dict) else {"texto": str(item)}
            texto = (" ".join(str(registro.get(k, "")) for k in
                              ("data", "tipo", "descricao", "id"))).strip() or "—"
            linha = QListWidgetItem(texto)
            linha.setData(Qt.ItemDataRole.UserRole,
                          str(registro.get("id") or texto))
            self.lista.addItem(linha)
        self.conteudo.mostrar_dados()
