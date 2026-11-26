# -*- coding: utf-8 -*-
"""Páginas da NIA Plugin Factory.

Cada página recebe ``ctx`` por construtor e expõe ``recarregar()``.
Nenhuma página importa core/services/integrations no topo: os serviços são
obtidos de ``ctx`` de forma defensiva e operações longas apenas emitem sinais.
"""
from __future__ import annotations

from typing import Any, Iterable

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from ..widgets import HeaderBar, StateStack

__all__ = ["BasePage", "NOMES_PAGINAS"]

# chave -> (módulo, classe, título, ícone). Ordem do UI_MASTER_PLAN.md.
NOMES_PAGINAS: list[tuple[str, str, str, str, str]] = [
    ("dashboard", "dashboard", "DashboardPage", "Visão geral", "▣"),
    ("projects", "projects", "ProjectsPage", "Projetos", "▤"),
    ("repositories", "repositories", "RepositoriesPage", "Repositórios", "▥"),
    ("queue", "queue", "QueuePage", "Fila", "▦"),
    ("opencode", "opencode", "OpenCodePage", "OpenCode", "▧"),
    ("builds", "builds", "BuildsPage", "Builds", "▨"),
    ("compatibility", "compatibility", "CompatibilityPage", "Compatibilidade", "▩"),
    ("updates", "updates", "UpdatesPage", "Atualizações", "◈"),
    ("tests_page", "tests_page", "TestsPage", "Testes", "◉"),
    ("catalog", "catalog", "CatalogPage", "Catálogo", "◑"),
    ("history", "history", "HistoryPage", "Histórico", "◐"),
    ("settings_page", "settings_page", "SettingsPage", "Configurações", "⚙"),
    ("new_project", "new_project", "NewProjectPage", "Novo projeto", "＋"),
]


class BasePage(QWidget):
    """Casca comum: cabeçalho, estados e contrato de carregamento assíncrono."""

    carregar_solicitado = pyqtSignal()

    def __init__(self, ctx: Any, *, titulo: str, subtitulo: str = "",
                 acoes: Iterable[QPushButton] | None = None,
                 colunas: Iterable[str] | None = None,
                 vista: QWidget | None = None,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.ctx = ctx
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(16)
        self.cabecalho = HeaderBar(titulo, subtitulo=subtitulo, nivel="titulo",
                                   acoes=acoes, parent=self)
        self.conteudo = StateStack(colunas=colunas, vista=vista, parent=self)
        layout.addWidget(self.cabecalho)
        layout.addWidget(self.conteudo, 1)

    @property
    def tabela(self):
        return self.conteudo.tabela

    def servico(self, nome: str) -> Any:
        """Serviço injetado, ou None quando o ctx não o oferece."""
        try:
            return getattr(self.ctx, nome, None)
        except Exception:  # ctx de teste com __getattr__ restritivo
            return None

    def recarregar(self) -> None:
        """Sinaliza ao consumidor que os dados devem ser carregados fora da GUI."""
        self.conteudo.mostrar_carregando()
        self.carregar_solicitado.emit()

    def apresentar(self, dados: Any) -> None:
        """Entrega dados reais do consumidor (nunca dados fictícios)."""
        if not dados:
            self.conteudo.mostrar_vazio()
            return
        self._popular(dados)
        self.conteudo.mostrar_dados()

    def falhar(self, mensagem: str) -> None:
        self.conteudo.mostrar_erro(mensagem)

    def _popular(self, dados: Any) -> None:
        if self.tabela is not None:
            self.tabela.definir_linhas(self._linhas(dados))

    @staticmethod
    def _linhas(dados: Any) -> list[Any]:
        if isinstance(dados, dict):
            for chave in ("linhas", "projetos", "jobs", "repositorios", "builds",
                          "itens", "resultados", "registros", "versoes", "mudancas"):
                valor = dados.get(chave)
                if isinstance(valor, list):
                    return valor
            return []
        if isinstance(dados, (list, tuple)):
            return list(dados)
        return []

    @staticmethod
    def acao_bloqueada(botao: QPushButton, motivo: str) -> None:
        botao.setEnabled(False)
        botao.setToolTip(motivo)

    @staticmethod
    def acao_liberada(botao: QPushButton, tooltip: str = "") -> None:
        botao.setEnabled(True)
        if tooltip:
            botao.setToolTip(tooltip)
