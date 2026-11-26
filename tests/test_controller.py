from __future__ import annotations

import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest
from PyQt6.QtWidgets import QApplication

from app.bootstrap import FactoryContext
from app.config import Settings
from app.controller import FactoryController
from ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app_qt():
    return QApplication.instance() or QApplication([])


def _processar():
    for _ in range(30):
        QApplication.processEvents()
        time.sleep(0.01)
    QApplication.processEvents()


def test_controlador_carrega_kpis_reais(tmp_root, app_qt):
    ctx = FactoryContext(Settings(tmp_root))
    ctx.projetos.criar("Demo", "local", "abc123")
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    controlador.carregar_tudo()
    _processar()
    pagina = janela.pagina("dashboard")
    assert pagina.kpis[0].valor == "1"
    assert pagina.tabela_recentes.rowCount() == 1
    janela.close()
    ctx.desligamento.executar()


def test_controlador_carrega_fila(tmp_root, app_qt):
    ctx = FactoryContext(Settings(tmp_root))
    projeto = ctx.projetos.criar("Fila", "local", "abc123")
    ctx.fila.enfileirar(projeto["id"], 1, priority=5)
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    janela.ir_para("queue")
    _processar()
    pagina = janela.pagina("queue")
    assert pagina.tabela.rowCount() == 1
    janela.close()
    ctx.desligamento.executar()


def test_validacao_rejeita_url_com_credencial(tmp_root, app_qt):
    ctx = FactoryContext(Settings(tmp_root))
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)

    class PaginaFalsa:
        resultado = None

        def apresentar_validacao(self, ok, motivo=""):
            self.resultado = (ok, motivo)

    pagina = PaginaFalsa()
    controlador._validar_origem({"origem": "https://user:pass@example.com/r.git"}, pagina)
    assert pagina.resultado is not None
    assert pagina.resultado[0] is False
    janela.close()
    ctx.desligamento.executar()


def test_abrir_opencode_nao_bloqueia_nem_lanca(tmp_root, app_qt, monkeypatch):
    ctx = FactoryContext(Settings(tmp_root))
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)

    def quebrar(*_args, **_kwargs):
        raise RuntimeError("opencode ausente")

    monkeypatch.setattr(ctx.opencode, "argv", quebrar)
    controlador.abrir_opencode()  # não pode lançar na thread da GUI
    _processar()
    assert "opencode ausente" in janela.statusBar().currentMessage()
    janela.close()
    ctx.desligamento.executar()


def test_cancelar_job_uso_id_da_linha(tmp_root, app_qt, monkeypatch):
    import app.controller as modulo

    ctx = FactoryContext(Settings(tmp_root))
    projeto = ctx.projetos.criar("Fila", "local", "abc123")
    primeiro = ctx.fila.enfileirar(projeto["id"], 1, priority=1)
    segundo = ctx.fila.enfileirar(projeto["id"], 2, priority=9)
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    janela.ir_para("queue")
    _processar()
    pagina = janela.pagina("queue")
    assert set(pagina._ids) == {primeiro["id"], segundo["id"]}

    monkeypatch.setattr(
        modulo.QMessageBox, "question",
        lambda *_a, **_k: modulo.QMessageBox.StandardButton.Yes)
    controlador._cancelar_job(pagina._ids[0])
    _processar()
    assert ctx.fila.obter(pagina._ids[0])["status"] == "cancelado"
    janela.close()
    ctx.desligamento.executar()


def test_iniciar_job_respeita_selecao(tmp_root, app_qt):
    ctx = FactoryContext(Settings(tmp_root))
    projeto = ctx.projetos.criar("Fila", "local", "abc123")
    baixa = ctx.fila.enfileirar(projeto["id"], 1, priority=1)
    alta = ctx.fila.enfileirar(projeto["id"], 2, priority=9)
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    controlador._iniciar_job(baixa["id"])
    _processar()
    assert ctx.fila.obter(baixa["id"])["status"] == "running"
    assert ctx.fila.obter(alta["id"])["status"] == "pending"
    janela.close()
    ctx.desligamento.executar()


def test_instalacao_bloqueada_enquanto_nia_adapta(tmp_root, app_qt):
    ctx = FactoryContext(Settings(tmp_root))
    assert ctx.settings.instalacao_experimental_habilitada is False
    projeto = ctx.projetos.criar("Bloqueio", "local", "abc123")
    build = ctx.builds.construir(
        projeto["id"], "1.0.0", "MIT", "adaptador.py",
        {"adaptador.py": b"def executar(): return 1\n"})
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    janela.ir_para("builds")
    _processar()
    controlador._instalar_build(build["id"])
    _processar()
    assert "adaptação" in janela.statusBar().currentMessage()
    janela.close()
    ctx.desligamento.executar()


def test_validar_e_exportar_build_com_artefato(tmp_root, app_qt, monkeypatch):
    import app.controller as modulo

    ctx = FactoryContext(Settings(tmp_root))
    projeto = ctx.projetos.criar("Plugin", "local", "abc123")
    build = ctx.builds.construir(
        projeto["id"], "1.0.0", "MIT", "adaptador.py",
        {"adaptador.py": b"def executar(): return 1\n"})
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)

    controlador._validar_build(build["id"])
    _processar()
    assert "válid" in janela.statusBar().currentMessage().lower()

    destino = tmp_root / "exportado.niateck"
    monkeypatch.setattr(
        modulo.QFileDialog, "getSaveFileName",
        lambda *_a, **_k: (str(destino), ""))
    controlador._exportar_build(build["id"])
    _processar()
    assert destino.is_file()
    assert ctx.builds.hash(destino) == build["sha256"]
    janela.close()
    ctx.desligamento.executar()


def test_acoes_de_builds_e_catalogo_conectadas(tmp_root, app_qt):
    ctx = FactoryContext(Settings(tmp_root))
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    janela.ir_para("builds")
    _processar()
    janela.pagina("builds").instalar_solicitado.emit("build_inexistente")
    _processar()
    assert "inexistente" in janela.statusBar().currentMessage()
    janela.ir_para("catalog")
    _processar()
    janela.pagina("catalog").instalar_solicitado.emit("build_inexistente")
    _processar()
    assert "inexistente" in janela.statusBar().currentMessage()
    janela.close()
    ctx.desligamento.executar()
