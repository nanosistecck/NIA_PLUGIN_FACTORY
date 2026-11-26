# -*- coding: utf-8 -*-
"""Novo projeto: formulário; nenhuma importação é executada na GUI."""
from __future__ import annotations

from typing import Any

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QSpinBox, QVBoxLayout, QWidget,
)

from . import BasePage
from ..widgets import make_button


class NewProjectPage(BasePage):
    validar_solicitado = pyqtSignal(dict)
    importar_solicitado = pyqtSignal(dict)
    selecionar_local_solicitado = pyqtSignal()
    cancelado = pyqtSignal()

    def __init__(self, ctx, parent=None):
        self.b_validar = make_button("Validar", "primary",
                                     "Validar origem e revisão sem importar")
        self.b_importar = make_button("Importar", "",
                                      "Valide a origem antes de importar")
        self.b_cancelar = make_button("Cancelar", "",
                                      "Descartar o formulário")
        super().__init__(
            ctx, titulo="Novo projeto", subtitulo="Origem, revisão e modo de importação",
            acoes=[self.b_validar, self.b_importar, self.b_cancelar], parent=parent,
        )

        formulario = QWidget()
        layout = QVBoxLayout(formulario)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        campos = QFormLayout()
        self.origem = QLineEdit()
        self.origem.setPlaceholderText("URL HTTPS ou caminho local")
        self.origem.setToolTip("Origem verificada antes de qualquer importação")
        self.b_local = make_button("Selecionar local…", "",
                                   "Solicitar seleção de pasta ao consumidor")
        linha_origem = QHBoxLayout()
        linha_origem.addWidget(self.origem, 1)
        linha_origem.addWidget(self.b_local)
        self.nome = QLineEdit()
        self.nome.setPlaceholderText("Preenchido automaticamente quando possível")
        self.revisao = QLineEdit()
        self.revisao.setPlaceholderText("Ref fixa (branch, tag ou SHA)")
        self.modo = QComboBox()
        self.modo.addItems(["integral", "seletivo", "analise"])
        self.modo.setToolTip("Modo de importação do projeto")
        campos.addRow("Origem", linha_origem)
        campos.addRow("Nome", self.nome)
        campos.addRow("Revisão", self.revisao)
        campos.addRow("Modo", self.modo)
        layout.addLayout(campos)

        avancadas = QGroupBox("Opções avançadas")
        avancadas.setProperty("class", "card")
        opcoes = QVBoxLayout(avancadas)
        self.na_fila = QCheckBox("Enfileirar após importar")
        self.na_fila.setToolTip("A fila é controlada pelo serviço de fila")
        self.prioridade = QSpinBox()
        self.prioridade.setRange(1, 9)
        self.prioridade.setValue(5)
        self.prioridade.setToolTip("Prioridade numérica (1 = mais alta)")
        self.validar_antes = QCheckBox("Validar pacote antes de importar")
        self.validar_antes.setChecked(True)
        linha_prioridade = QHBoxLayout()
        linha_prioridade.addWidget(QLabel("Prioridade"))
        linha_prioridade.addWidget(self.prioridade)
        linha_prioridade.addStretch(1)
        opcoes.addWidget(self.na_fila)
        opcoes.addWidget(self.validar_antes)
        opcoes.addLayout(linha_prioridade)
        layout.addWidget(avancadas)

        self.rotulo_estado = QLabel("Preencha a origem para validar.")
        self.rotulo_estado.setProperty("class", "meta")
        layout.addWidget(self.rotulo_estado)
        layout.addStretch(1)

        antigo = self.conteudo.widget(3)
        if antigo is not None:
            self.conteudo.removeWidget(antigo)
            antigo.deleteLater()
        self.conteudo.insertWidget(3, formulario)
        self.conteudo.vista = formulario

        self.b_validar.clicked.connect(self._validar)
        self.b_importar.clicked.connect(self._importar)
        self.b_cancelar.clicked.connect(self.cancelado)
        self.b_local.clicked.connect(self.selecionar_local_solicitado)
        self.origem.textChanged.connect(self._origem_mudou)
        self.acao_bloqueada(self.b_importar, "Valide a origem antes de importar")

    def _dados(self) -> dict:
        return {
            "origem": self.origem.text().strip(),
            "nome": self.nome.text().strip(),
            "revisao": self.revisao.text().strip(),
            "modo": self.modo.currentText(),
            "fila": self.na_fila.isChecked(),
            "prioridade": self.prioridade.value(),
            "validar_antes": self.validar_antes.isChecked(),
        }

    def _origem_mudou(self, texto: str) -> None:
        if not texto.strip():
            self.acao_bloqueada(self.b_importar, "Informe a origem do projeto")
            self.rotulo_estado.setText("Preencha a origem para validar.")
        else:
            self.acao_bloqueada(self.b_importar, "Valide a origem antes de importar")
            self.rotulo_estado.setText("Origem informada. Valide antes de importar.")

    def _validar(self) -> None:
        if not self.origem.text().strip():
            self.falhar("Informe uma origem válida (URL ou caminho local).")
            return
        self.conteudo.mostrar_carregando("Validando origem…")
        self.validar_solicitado.emit(self._dados())

    def _importar(self) -> None:
        self.conteudo.mostrar_carregando("Importando projeto…")
        self.importar_solicitado.emit(self._dados())

    def apresentar_validacao(self, ok: bool, motivo: str = "") -> None:
        """Resultado da validação enviado pelo consumidor."""
        self.conteudo.mostrar_dados()
        if ok:
            self.acao_liberada(self.b_importar, "Importar origem validada")
            self.rotulo_estado.setText("Origem validada.")
        else:
            self.acao_bloqueada(self.b_importar, motivo or "Origem inválida")
            self.rotulo_estado.setText(motivo or "Origem inválida")

    def apresentar(self, dados: Any) -> None:
        if isinstance(dados, dict):
            self.origem.setText(str(dados.get("origem", "")))
            self.nome.setText(str(dados.get("nome", "")))
            self.revisao.setText(str(dados.get("revisao", "")))
        self.conteudo.mostrar_dados()
