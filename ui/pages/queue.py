# -*- coding: utf-8 -*-
"""Fila de trabalhos: prioridade, fases e ações seguras."""
from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QLabel, QLineEdit

from . import BasePage
from ..widgets import make_button


class QueuePage(BasePage):
    iniciar_solicitado = pyqtSignal(str)
    cancelar_solicitado = pyqtSignal(str)
    pausa_solicitada = pyqtSignal(str)
    reordenar_solicitado = pyqtSignal(list)

    def __init__(self, ctx, parent=None):
        self.b_iniciar = make_button("Iniciar", "primary", "Selecione um job pendente")
        self.b_pausar = make_button("Solicitar pausa segura", "",
                                    "Selecione um job ativo")
        self.b_cancelar = make_button("Cancelar", "",
                                      "Selecione um job cancelável")
        self.b_reordenar = make_button("Reordenar pendentes", "",
                                       "Selecione ao menos dois jobs pendentes")
        super().__init__(
            ctx, titulo="Fila", subtitulo="Trabalhos priorizados por workspace",
            acoes=[self.b_iniciar, self.b_pausar, self.b_cancelar, self.b_reordenar],
            colunas=["Prioridade", "Projeto", "Fase", "Estado", "Progresso",
                     "Sessão", "Atualizado"], parent=parent,
        )
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText("Filtrar jobs (Ctrl+F)")
        self.filtro.textChanged.connect(self._filtrar)
        self.layout().insertWidget(1, self.filtro)

        self.legenda = QLabel("Selecione um job para habilitar as ações.")
        self.legenda.setProperty("class", "meta")
        self.layout().insertWidget(2, self.legenda)

        self._ids: list[str] = []
        self.tabela.selecao_mudou.connect(self._ao_selecionar)
        self.b_iniciar.clicked.connect(lambda: self._emitir(self.iniciar_solicitado))
        self.b_cancelar.clicked.connect(lambda: self._emitir(self.cancelar_solicitado))
        self.b_pausar.clicked.connect(lambda: self._emitir(self.pausa_solicitada))
        self.b_reordenar.clicked.connect(self._reordenar)
        for botao, motivo in (
            (self.b_iniciar, "Selecione um job pendente"),
            (self.b_pausar, "Selecione um job ativo"),
            (self.b_cancelar, "Selecione um job cancelável"),
            (self.b_reordenar, "Selecione ao menos dois jobs pendentes"),
        ):
            self.acao_bloqueada(botao, motivo)

    def apresentar(self, dados) -> None:
        """Recebe também os IDs reais dos jobs, alinhados às linhas da tabela."""
        if isinstance(dados, dict):
            self._ids = list(dados.get("ids") or [])
        super().apresentar(dados)

    def _id_da_linha(self, linha: int) -> str:
        if 0 <= linha < len(self._ids):
            return self._ids[linha]
        item = self.tabela.item(linha, 1)
        return item.text() if item else ""

    def _emitir(self, sinal) -> None:
        linha = self.tabela.linha_atual()
        if linha < 0:
            return
        sinal.emit(self._id_da_linha(linha))

    def _reordenar(self) -> None:
        pendentes = [self._id_da_linha(i)
                     for i in range(self.tabela.rowCount())
                     if not self.tabela.isRowHidden(i) and self._id_da_linha(i)]
        self.reordenar_solicitado.emit(pendentes)

    def _ao_selecionar(self, linha: int) -> None:
        estado = self.tabela.item(linha, 3)
        texto = estado.text().casefold() if estado else ""
        self.legenda.setText(f"Job selecionado: {self.tabela.dados_linha(linha)[1] if self.tabela.columnCount() > 1 else linha}")
        if "pend" in texto:
            self.acao_liberada(self.b_iniciar, "Iniciar job pendente")
        else:
            self.acao_bloqueada(self.b_iniciar, "Job não está pendente")
        if "ativ" in texto or "exec" in texto:
            self.acao_liberada(self.b_pausar, "Solicitar pausa segura")
        else:
            self.acao_bloqueada(self.b_pausar, "Job não está ativo")
        if texto:
            self.acao_liberada(self.b_cancelar, "Cancelar job selecionado")
        else:
            self.acao_bloqueada(self.b_cancelar, "Selecione um job cancelável")
        if self.tabela.rowCount() >= 2:
            self.acao_liberada(self.b_reordenar, "Reordenar jobs pendentes")
        else:
            self.acao_bloqueada(self.b_reordenar, "Selecione ao menos dois jobs pendentes")

    def _filtrar(self, texto: str) -> None:
        for linha in range(self.tabela.rowCount()):
            valores = " ".join(self.tabela.dados_linha(linha)).casefold()
            self.tabela.setRowHidden(linha, bool(texto) and texto.casefold() not in valores)
