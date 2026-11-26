# -*- coding: utf-8 -*-
"""OpenCode: dados verificados da CLI; TUI aberta pelo consumidor (sem chat)."""
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QFormLayout, QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from . import BasePage
from ..widgets import StatusChip, make_button


class OpenCodePage(BasePage):
    abrir_solicitado = pyqtSignal()
    retomar_solicitado = pyqtSignal(str)
    copiar_prompt_solicitado = pyqtSignal(str)
    abrir_pasta_solicitado = pyqtSignal(str)
    encerrar_solicitado = pyqtSignal(str)

    def __init__(self, ctx, parent=None):
        self.b_abrir = make_button("Abrir TUI", "primary",
                                   "Abrir a TUI original do OpenCode")
        self.b_retomar = make_button("Retomar sessão", "",
                                     "Nenhuma sessão carregada")
        self.b_copiar = make_button("Copiar prompt", "",
                                    "Selecione uma sessão com prompt")
        self.b_pasta = make_button("Abrir pasta", "", "Workspace não informado")
        self.b_encerrar = make_button("Encerrar seguro", "",
                                      "Nenhum processo verificado")
        super().__init__(
            ctx, titulo="OpenCode", subtitulo="Sessão e processo verificados",
            acoes=[self.b_abrir, self.b_retomar, self.b_copiar, self.b_pasta,
                   self.b_encerrar], parent=parent,
        )

        painel = QWidget()
        layout = QVBoxLayout(painel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        campos = QFormLayout()
        self.rotulo_versao = QLabel("—")
        self.rotulo_workspace = QLabel("—")
        self.rotulo_sessao = QLabel("—")
        self.rotulo_pid = QLabel("—")
        self.rotulo_checkpoint = QLabel("—")
        self.chip = StatusChip("Processo não verificado", "neutro")
        for rotulo in (self.rotulo_versao, self.rotulo_workspace, self.rotulo_sessao,
                       self.rotulo_pid, self.rotulo_checkpoint):
            rotulo.setProperty("class", "mono")
        campos.addRow("Versão", self.rotulo_versao)
        campos.addRow("Workspace", self.rotulo_workspace)
        campos.addRow("Sessão", self.rotulo_sessao)
        campos.addRow("PID verificado", self.rotulo_pid)
        campos.addRow("Último checkpoint", self.rotulo_checkpoint)
        campos.addRow("Estado", self.chip)
        layout.addLayout(campos)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Saída sanitizada pelo consumidor.")
        layout.addWidget(self.log, 1)

        antigo = self.conteudo.widget(3)
        if antigo is not None:
            self.conteudo.removeWidget(antigo)
            antigo.deleteLater()
        self.conteudo.insertWidget(3, painel)
        self.conteudo.vista = painel

        self.b_abrir.clicked.connect(self.abrir_solicitado)
        self.b_retomar.clicked.connect(lambda: self._emitir_sessao(self.retomar_solicitado))
        self.b_copiar.clicked.connect(lambda: self._emitir_sessao(self.copiar_prompt_solicitado))
        self.b_pasta.clicked.connect(lambda: self._emitir_valor(self.abrir_pasta_solicitado,
                                                               self.rotulo_workspace.text()))
        self.b_encerrar.clicked.connect(lambda: self._emitir_valor(self.encerrar_solicitado,
                                                                  self.rotulo_pid.text()))
        self._atualizar({})

    def _emitir_sessao(self, sinal) -> None:
        valor = self.rotulo_sessao.toolTip() or self.rotulo_sessao.text()
        if valor and valor != "—":
            sinal.emit(valor)

    @staticmethod
    def _emitir_valor(sinal, valor: str) -> None:
        if valor and valor != "—":
            sinal.emit(valor)

    def apresentar(self, dados: Any) -> None:
        if not isinstance(dados, dict) or not dados:
            super().apresentar(dados)
            self._atualizar({})
            return
        self.rotulo_versao.setText(str(dados.get("versao") or "—"))
        self.rotulo_workspace.setText(str(dados.get("workspace") or "—"))
        sessao = dados.get("sessao") or {}
        self.rotulo_sessao.setText(str(sessao.get("id") or "—"))
        self.rotulo_sessao.setToolTip(str(sessao.get("id") or ""))
        pid = dados.get("pid")
        self.rotulo_pid.setText(str(pid or "—"))
        self.rotulo_checkpoint.setText(str(dados.get("checkpoint") or "—"))
        self.log.setPlainText("\n".join(str(x) for x in dados.get("logs") or []))
        self.chip.set_texto("Processo verificado" if pid else "Processo não verificado")
        self.chip.set_tom("sucesso" if pid else "neutro")
        self.conteudo.mostrar_dados()
        self._atualizar(dados)

    def _atualizar(self, dados: dict) -> None:
        sessao = bool(dados.get("sessao"))
        pid = bool(dados.get("pid"))
        workspace = bool(dados.get("workspace"))
        self.acao_liberada(self.b_abrir, "Abrir TUI original (QProcess pelo consumidor)")
        if sessao:
            self.acao_liberada(self.b_retomar, "Retomar sessão verificada")
            self.acao_liberada(self.b_copiar, "Copiar prompt da sessão")
        else:
            self.acao_bloqueada(self.b_retomar, "Nenhuma sessão carregada")
            self.acao_bloqueada(self.b_copiar, "Nenhuma sessão com prompt")
        if workspace:
            self.acao_liberada(self.b_pasta, "Abrir workspace no gerenciador")
        else:
            self.acao_bloqueada(self.b_pasta, "Workspace não informado")
        if pid:
            self.acao_liberada(self.b_encerrar, "Encerrar apenas o PID verificado")
        else:
            self.acao_bloqueada(self.b_encerrar, "Nenhum processo verificado")
