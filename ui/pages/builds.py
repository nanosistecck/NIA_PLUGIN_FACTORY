# -*- coding: utf-8 -*-
"""Builds: hashes, versões e ações com aprovação explícita."""
from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QLineEdit

from . import BasePage
from ..widgets import make_button


class BuildsPage(BasePage):
    validar_solicitado = pyqtSignal(str)
    exportar_solicitado = pyqtSignal(str)
    instalar_solicitado = pyqtSignal(str)
    publicar_solicitado = pyqtSignal(str)
    restaurar_solicitado = pyqtSignal(str)

    def __init__(self, ctx, parent=None):
        self.b_validar = make_button("Validar", "primary", "Selecione um build")
        self.b_exportar = make_button("Exportar", "", "Selecione um build")
        self.b_instalar = make_button("Instalar experimental", "",
                                      "Selecione um build validado com backup")
        self.b_publicar = make_button("Publicar", "",
                                      "Publicação exige aprovação humana explícita")
        self.b_restaurar = make_button("Restaurar em staging", "",
                                       "Selecione uma versão registrada")
        super().__init__(
            ctx, titulo="Builds", subtitulo="Pacotes .niateck, versões e provenance",
            acoes=[self.b_validar, self.b_exportar, self.b_instalar,
                   self.b_publicar, self.b_restaurar],
            colunas=["Versão", "Hash", "Tamanho", "SDK", "Testes", "Provenance",
                     "Estado"], parent=parent,
        )
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar builds por hash ou versão (Ctrl+F)")
        self.filtro.textChanged.connect(self._filtrar)
        self.layout().insertWidget(1, self.filtro)

        self.tabela.selecao_mudou.connect(self._ao_selecionar)
        self.b_validar.clicked.connect(lambda: self._emitir(self.validar_solicitado))
        self.b_exportar.clicked.connect(lambda: self._emitir(self.exportar_solicitado))
        self.b_instalar.clicked.connect(lambda: self._emitir(self.instalar_solicitado))
        self.b_publicar.clicked.connect(lambda: self._emitir(self.publicar_solicitado))
        self.b_restaurar.clicked.connect(lambda: self._emitir(self.restaurar_solicitado))
        for botao, motivo in (
            (self.b_validar, "Selecione um build na tabela"),
            (self.b_exportar, "Selecione um build na tabela"),
            (self.b_instalar, "Instalação exige validação e backup"),
            (self.b_publicar, "Publicação exige aprovação humana explícita"),
            (self.b_restaurar, "Selecione uma versão registrada"),
        ):
            self.acao_bloqueada(botao, motivo)

    def _emitir(self, sinal) -> None:
        linha = self.tabela.linha_atual()
        if linha < 0:
            return
        item = self.tabela.item(linha, 0) or self.tabela.item(linha, 1)
        if item:
            sinal.emit(item.text())

    def _ao_selecionar(self, linha: int) -> None:
        valores = self.tabela.dados_linha(linha)
        estado = valores[6].casefold() if len(valores) > 6 else ""
        if not valores:
            return
        self.acao_liberada(self.b_validar, "Validar build selecionado")
        self.acao_liberada(self.b_exportar, "Exportar build selecionado")
        if "aprov" in estado or "valid" in estado:
            self.acao_liberada(self.b_instalar, "Instalar experimentalmente com backup")
        else:
            self.acao_bloqueada(self.b_instalar, "Build não validado")
        self.acao_bloqueada(self.b_publicar,
                            "Publicação exige aprovação humana explícita")
        self.acao_liberada(self.b_restaurar, "Restaurar versão em staging")

    def _filtrar(self, texto: str) -> None:
        for linha in range(self.tabela.rowCount()):
            valores = " ".join(self.tabela.dados_linha(linha)).casefold()
            self.tabela.setRowHidden(linha, bool(texto) and texto.casefold() not in valores)
