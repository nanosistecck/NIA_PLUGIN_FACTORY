# -*- coding: utf-8 -*-
"""Configurações: preferências locais, sem segredos e sem I/O na GUI."""
from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QLabel, QLineEdit,
    QPlainTextEdit, QSpinBox, QVBoxLayout, QWidget,
)

from . import BasePage
from ..widgets import make_button


class SettingsPage(BasePage):
    detectar_solicitado = pyqtSignal()
    testar_solicitado = pyqtSignal(str)
    salvar_solicitado = pyqtSignal(dict)
    restaurar_solicitado = pyqtSignal()
    tema_mudou_solicitado = pyqtSignal(str)

    def __init__(self, ctx, parent=None):
        self.b_detectar = make_button("Detectar", "primary",
                                      "Detectar ambiente sem instalar nada")
        self.b_testar = make_button("Testar conexão", "",
                                    "Nenhum destino selecionado")
        self.b_salvar = make_button("Salvar", "", "Persistir preferências")
        self.b_restaurar = make_button("Restaurar padrões", "",
                                       "Reverter preferências aos padrões")
        super().__init__(
            ctx, titulo="Configurações",
            subtitulo="Ambiente, integrações e preferências (não armazenar segredos)",
            acoes=[self.b_detectar, self.b_testar, self.b_salvar, self.b_restaurar],
            parent=parent,
        )

        painel = QWidget()
        layout = QVBoxLayout(painel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.campos: dict[str, QWidget] = {}
        ambiente = self._secao("Ambiente", [
            ("Comando OpenCode", self._texto("opencode_cmd", "opencode")),
            ("Raiz da NIA", self._texto("nia_root", "—")),
        ])
        layout.addWidget(ambiente)

        integracoes = QGroupBox("Integrações detectadas")
        integracoes.setProperty("class", "card")
        lista = QFormLayout(integracoes)
        self.estados: dict[str, QLabel] = {}
        for nome in ("NIA", "OpenCode", "GitHub"):
            rotulo = QLabel("—")
            rotulo.setProperty("class", "meta")
            self.estados[nome] = rotulo
            lista.addRow(nome, rotulo)
        layout.addWidget(integracoes)

        armazenamento = self._secao("Armazenamento", [
            ("Banco de dados", self._texto("database", "—")),
            ("Backups", self._texto("backups", "—")),
        ])
        layout.addWidget(armazenamento)

        automacao = QGroupBox("Automação e desempenho")
        automacao.setProperty("class", "card")
        auto_layout = QFormLayout(automacao)
        self.debounce = QSpinBox()
        self.debounce.setRange(0, 5000)
        self.debounce.setSuffix(" ms")
        self.watcher = QCheckBox("Observar mudanças em arquivos")
        self.watcher.setChecked(True)
        auto_layout.addRow("Debounce do watcher", self.debounce)
        auto_layout.addRow("Watcher", self.watcher)
        layout.addWidget(automacao)

        seguranca = QGroupBox("Segurança e notificações")
        seguranca.setProperty("class", "card")
        seg_layout = QFormLayout(seguranca)
        self.aprovacao = QCheckBox("Exigir aprovação para produção/publicação")
        self.aprovacao.setChecked(True)
        self.aprovacao.setEnabled(False)
        self.aprovacao.setToolTip("Sempre obrigatório: não pode ser desativado pela UI")
        self.notificacoes = QCheckBox("Notificações do sistema")
        self.tema = QComboBox()
        self.tema.addItems(["dark", "light"])
        self.tema.setToolTip("Tema aplicado imediatamente; persistido pelo MainWindow")
        seg_layout.addRow("Aprovação", self.aprovacao)
        seg_layout.addRow("Notificações", self.notificacoes)
        seg_layout.addRow("Tema", self.tema)
        layout.addWidget(seguranca)

        self.logs = QPlainTextEdit()
        self.logs.setReadOnly(True)
        self.logs.setPlaceholderText("Logs sanitizados pelo consumidor.")
        layout.addWidget(self.logs, 1)

        antigo = self.conteudo.widget(3)
        if antigo is not None:
            self.conteudo.removeWidget(antigo)
            antigo.deleteLater()
        self.conteudo.insertWidget(3, painel)
        self.conteudo.vista = painel

        self.b_detectar.clicked.connect(self._detectar)
        self.b_testar.clicked.connect(self._testar)
        self.b_salvar.clicked.connect(self._salvar)
        self.b_restaurar.clicked.connect(self.restaurar_solicitado)
        self.tema.currentTextChanged.connect(self.tema_mudou_solicitado)
        self.acao_bloqueada(self.b_testar, "Detecte as integrações antes de testar")

    def _texto(self, chave: str, valor: str) -> QLineEdit:
        campo = QLineEdit(valor)
        campo.setReadOnly(True)
        campo.setToolTip("Valor detectado; edição é feita pelo consumidor")
        self.campos[chave] = campo
        return campo

    def _secao(self, titulo: str, linhas: list[tuple[str, QWidget]]) -> QGroupBox:
        grupo = QGroupBox(titulo)
        grupo.setProperty("class", "card")
        layout = QFormLayout(grupo)
        for nome, campo in linhas:
            layout.addRow(nome, campo)
        return grupo

    def _detectar(self) -> None:
        self.conteudo.mostrar_carregando("Detectando integrações…")
        self.detectar_solicitado.emit()

    def _testar(self) -> None:
        alvo = ""
        for nome, rotulo in self.estados.items():
            if rotulo.text() not in ("—", ""):
                alvo = nome
                break
        if alvo:
            self.testar_solicitado.emit(alvo)

    def _salvar(self) -> None:
        self.salvar_solicitado.emit({
            "opencode_cmd": self.campos["opencode_cmd"].text(),
            "theme": self.tema.currentText(),
            "watcher_debounce": self.debounce.value() / 1000,
            "notificacoes": self.notificacoes.isChecked(),
        })

    def apresentar(self, dados):
        if not isinstance(dados, dict) or not dados:
            super().apresentar(dados)
            return
        for chave, valor in dados.items():
            if chave in self.campos:
                self.campos[chave].setText(str(valor))
            if chave in self.estados:
                self.estados[chave].setText(str(valor))
        if dados.get("theme") in ("dark", "light"):
            self.tema.setCurrentText(dados["theme"])
        self.logs.setPlainText(str(dados.get("logs") or ""))
        if any(v.text() not in ("—", "") for v in self.estados.values()):
            self.acao_liberada(self.b_testar, "Testar integração detectada")
        self.conteudo.mostrar_dados()
