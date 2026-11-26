# -*- coding: utf-8 -*-
"""Testes da unidade C (interface PyQt6) da NIA Plugin Factory.

pytest-qt NÃO é necessário: usamos QApplication com QT_QPA_PLATFORM=offscreen,
QTest e QWidget.grab(). Nenhuma janela alheia é capturada.
"""
from __future__ import annotations

import importlib
import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# O plugin offscreen no Windows não descobre fontes do sistema por conta própria;
# apontar para o diretório de fontes evita "tofu" nas capturas (teste apenas).
_windir = os.environ.get("WINDIR", r"C:\Windows")
_fontes = Path(_windir) / "Fonts"
if _fontes.is_dir():
    os.environ.setdefault("QT_QPA_FONTDIR", str(_fontes))

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QKeySequence
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QLineEdit

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = ROOT / "screenshots"

PAGINAS = [
    ("dashboard", "DashboardPage"),
    ("projects", "ProjectsPage"),
    ("new_project", "NewProjectPage"),
    ("queue", "QueuePage"),
    ("opencode", "OpenCodePage"),
    ("repositories", "RepositoriesPage"),
    ("builds", "BuildsPage"),
    ("compatibility", "CompatibilityPage"),
    ("updates", "UpdatesPage"),
    ("tests_page", "TestsPage"),
    ("catalog", "CatalogPage"),
    ("history", "HistoryPage"),
    ("settings_page", "SettingsPage"),
]


class FakeServico:
    """Servico de teste: nunca faz I/O, devolve uma resposta configuravel."""

    def __init__(self, retorno=None):
        self.retorno = [] if retorno is None else retorno
        self.chamadas: list[tuple[str, tuple, dict]] = []

    def __getattr__(self, nome):
        if nome.startswith("_"):
            raise AttributeError(nome)

        def metodo(*args, **kwargs):
            self.chamadas.append((nome, args, kwargs))
            return self.retorno

        return metodo


class FakeCtx:
    """Container de servicos injetado nas paginas (sem efeitos externos)."""

    def __init__(self):
        self.chamadas: list[str] = []
        self.theme = "dark"
        self.settings = FakeServico()
        self.tema_mudou = None

    def __getattr__(self, nome):
        if nome.startswith("_"):
            raise AttributeError(nome)
        return FakeServico([])

    def registrar(self, nome):
        self.chamadas.append(nome)


@pytest.fixture(scope="session")
def app():
    """Uma unica QApplication offscreen para toda a sessao de testes."""
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    application = QApplication.instance() or QApplication([])
    yield application


@pytest.fixture
def ctx():
    return FakeCtx()


# --------------------------------------------------------------------------
# Tokens / temas
# --------------------------------------------------------------------------

def test_paletas_sao_exatas_de_colors_json():
    from ui.themes import Tokens

    esperado = json.loads((ROOT / "design" / "COLORS.json").read_text(encoding="utf-8"))
    for tema in ("dark", "light"):
        tokens = Tokens(tema)
        for chave, valor in esperado[tema].items():
            assert getattr(tokens, chave) == valor, (tema, chave)


def test_qss_tem_estados_e_sem_blur_continuo():
    from ui.themes import qss

    folha = qss("dark") + qss("light")
    for trecho in (":focus", ":disabled", ":hover", "error", "border-radius"):
        assert trecho in folha, trecho
    assert "blur(" not in folha
    assert "backdrop-filter" not in folha


def test_troca_tema_muda_folha_e_estado(app, ctx):
    from ui.main_window import MainWindow

    janela = MainWindow(ctx)
    antes = janela.tema
    folha_antes = app.styleSheet()
    janela.alternar_tema()
    app.processEvents()
    assert janela.tema != antes
    assert app.styleSheet() != folha_antes
    from ui.themes import Tokens
    assert Tokens(janela.tema).is_dark == (janela.tema == "dark")
    janela.definir_tema("dark")


# --------------------------------------------------------------------------
# Janela principal
# --------------------------------------------------------------------------

def test_main_window_inicializa(app, ctx):
    from ui.main_window import MainWindow

    janela = MainWindow(ctx)
    assert janela.windowTitle() == "NIA Plugin Factory"
    assert janela.minimumWidth() == 960
    assert janela.minimumHeight() == 600
    assert janela.sidebar is not None
    assert janela.topo is not None
    assert janela.stack is not None
    assert janela.statusBar() is not None
    assert janela.stack.count() >= 1
    assert janela.chave_atual == "dashboard"


def test_sidebar_recolhivel(app, ctx):
    from ui.main_window import MainWindow

    janela = MainWindow(ctx)
    janela.show()
    app.processEvents()
    janela.sidebar.colapsar(True)
    app.processEvents()
    assert janela.sidebar.colapsado is True
    assert janela.sidebar.width() == 64
    janela.sidebar.colapsar(False)
    app.processEvents()
    assert janela.sidebar.colapsado is False
    assert janela.sidebar.width() == 224
    janela.close()


def test_navegacao_e_recarregar(app, ctx):
    from ui.main_window import MainWindow

    janela = MainWindow(ctx)
    janela.ir_para("queue")
    assert janela.chave_atual == "queue"
    assert janela.pagina_atual is not None
    janela.recarregar()
    assert janela.pagina_atual.conteudo.estado == "carregando"


def test_operacao_assincrona_e_apenas_interface(app):
    from ui.main_window import MainWindow, OperacaoAssincrona

    op = OperacaoAssincrona("importar")
    sinais = []
    op.iniciada.connect(lambda nome: sinais.append(("iniciada", nome)))
    op.concluida.connect(lambda nome, resultado: sinais.append(("concluida", nome)))
    op.cancelada.connect(lambda nome: sinais.append(("cancelada", nome)))

    def nunca_deve_rodar(*_a, **_k):
        raise AssertionError("operacao bloqueante executada na thread da GUI")

    op.iniciar(nunca_deve_rodar)
    op.cancelar()
    assert sinais == [("iniciada", "importar"), ("cancelada", "importar")]

    janela = MainWindow(FakeCtx())
    assert janela.operacao("importar") is janela.operacao("importar")


def test_ctrl_f_e_escape(app, ctx):
    from ui.main_window import MainWindow

    janela = MainWindow(ctx)
    janela.show()
    app.processEvents()
    QTest.keySequence(janela, QKeySequence("Ctrl+F"))
    app.processEvents()
    assert isinstance(QApplication.focusWidget(), QLineEdit)
    assert QApplication.focusWidget() is janela.topo.busca
    janela.topo.busca.setText("filtro")
    QTest.keySequence(janela.topo.busca, QKeySequence("Escape"))
    app.processEvents()
    assert janela.topo.busca.text() == ""
    janela.close()


# --------------------------------------------------------------------------
# Widgets
# --------------------------------------------------------------------------

def test_tabela_cabecalho_fixo_linha_40_e_dados_vazios(app):
    from ui.widgets import TableView

    tabela = TableView(["Projeto", "Estado"])
    assert tabela.rowCount() == 0
    assert tabela.verticalHeader().defaultSectionSize() == 40
    assert tabela.horizontalHeader().height() > 0
    tabela.definir_linhas([])
    assert tabela.rowCount() == 0
    tabela.definir_linhas([["alpha", "ok"], ["beta", "falha"]])
    assert tabela.rowCount() == 2
    assert tabela.dados_linha(1) == ["beta", "falha"]
    tabela.limpar()
    assert tabela.rowCount() == 0


def test_estados_vazio_carregando_erro(app):
    from ui.widgets import EmptyState, ErrorState, LoadingState, StateStack

    vazio = EmptyState("Nada por aqui", "Ainda nao ha dados.", acao="Tentar novamente")
    disparos = []
    vazio.acao_solicitada.connect(lambda: disparos.append("vazio"))
    vazio.botao_acao.click()
    assert disparos == ["vazio"]

    erro = ErrorState("Falha ao consultar")
    erro.tentar_novamente.connect(lambda: disparos.append("erro"))
    erro.botao_tentar.click()
    assert "erro" in disparos

    carregando = LoadingState()
    assert carregando.barra.minimum() == 0
    assert carregando.barra.maximum() == 0  # indeterminado

    pilha = StateStack(colunas=["Nome"])
    assert pilha.estado == "vazio"
    pilha.mostrar_carregando()
    assert pilha.estado == "carregando"
    pilha.mostrar_erro("erro")
    assert pilha.estado == "erro"
    pilha.mostrar_dados()
    assert pilha.estado == "dados"


def test_widgets_de_status_e_progresso(app):
    from ui.widgets import ProgressStep, StatCard, StatusChip

    cartao = StatCard("Projetos ativos", "—", icone="P", hint="Sem dados carregados")
    cartao.set_valor("3")
    assert cartao.valor == "3"

    chip = StatusChip("Aprovado", tom="sucesso")
    chip.set_tom("erro")
    assert chip.tom == "erro"

    etapa = ProgressStep("Analise", "ativo")
    etapa.set_estado("concluido")
    assert etapa.estado == "concluido"


# --------------------------------------------------------------------------
# Páginas
# --------------------------------------------------------------------------

@pytest.mark.parametrize("modulo,classe", PAGINAS)
def test_pagina_instanciavel_com_ctx_falso(app, ctx, modulo, classe):
    pacote = importlib.import_module(f"ui.pages.{modulo}")
    tipo = getattr(pacote, classe)
    pagina = tipo(ctx)
    assert pagina.ctx is ctx
    assert callable(pagina.recarregar)
    pagina.recarregar()
    app.processEvents()
    pagina.apresentar([])
    app.processEvents()
    pagina.falhar("erro de teste")
    assert pagina.conteudo.estado == "erro"


def test_pagina_sem_servicos_nao_quebra(app):
    """ctx vazio: nenhuma pagina pode exigir core/services/integrations."""
    for modulo, classe in PAGINAS:
        pacote = importlib.import_module(f"ui.pages.{modulo}")
        pagina = getattr(pacote, classe)(object())
        pagina.recarregar()
        pagina.apresentar(None)


def test_dashboard_sem_dados_ficticios(app, ctx):
    from ui.pages.dashboard import DashboardPage

    pagina = DashboardPage(ctx)
    assert all(c.valor == "—" for c in pagina.kpis)
    pagina.apresentar({"kpis": {"projetos": 2, "builds": 1, "alertas": 0, "sessoes": 1},
                       "projetos_recentes": [["p1", "ativo", "analise"]],
                       "alertas": [], "sessao": {}})
    app.processEvents()
    assert [c.valor for c in pagina.kpis][:2] == ["2", "1"]


# --------------------------------------------------------------------------
# Geometria e capturas (apenas a janela do app)
# --------------------------------------------------------------------------

def test_geometria_e_capturas(app, ctx):
    from ui.main_window import MainWindow

    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    janela = MainWindow(ctx)
    janela.definir_tema("dark")
    janela.show()
    app.processEvents()
    janela.ir_para("dashboard")
    pagina = janela.pagina_atual
    pagina.apresentar({
        "kpis": {"projetos": 2, "builds": 1, "alertas": 0, "sessoes": 1},
        "projetos_recentes": [["exemplo", "ativo", "analise"]],
        "alertas": [], "sessao": {},
    })
    app.processEvents()

    janela.resize(1440, 900)
    app.processEvents()
    largo = SCREENSHOTS / "factory_1440x900_dark.png"
    assert janela.grab().save(str(largo))
    assert largo.stat().st_size > 1000

    janela.definir_tema("light")
    janela.resize(960, 600)
    app.processEvents()
    compacto = SCREENSHOTS / "factory_960x600_light.png"
    assert janela.grab().save(str(compacto))
    assert compacto.stat().st_size > 1000

    assert janela.minimumWidth() <= 960
    assert janela.minimumHeight() <= 600
    janela.close()
