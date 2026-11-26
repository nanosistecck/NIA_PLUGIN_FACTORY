# -*- coding: utf-8 -*-
"""Validações adicionais com fixtures locais (sem rede e sem produção)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest
from PyQt6.QtCore import QCoreApplication, QThreadPool
from PyQt6.QtWidgets import QApplication

from app.bootstrap import FactoryContext
from app.config import Settings
from app.controller import FactoryController, QProcess_start
from core.build_engine import BuildEngine
from core.compatibility_engine import CompatibilityEngine
from core.project_manager import ProjectManager
from core.queue_engine import QueueEngine
from core.update_engine import UpdateEngine
from ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app_qt():
    return QApplication.instance() or QApplication([])


def _processar():
    for _ in range(30):
        QApplication.processEvents()
        time.sleep(0.01)
    QApplication.processEvents()


def test_upstream_com_adaptador_local_sem_rede(tmp_root):
    settings = Settings(tmp_root)
    settings.preparar_diretorios()
    settings.upstream_urls = ["https://github.com/org/repo.git"]

    class GitFake:
        def fetch(self, url):
            return {"revisao": "abc123", "alteracoes": [
                {"arquivo": "core/plugin_sdk.py", "tipo": "modificado"}]}

    engine = UpdateEngine(settings.banco(), settings, git=GitFake())
    mudancas = engine.verificar_upstream()
    assert len(mudancas) == 1
    assert mudancas[0]["origem"] == "upstream"
    staging = engine.preparar_staging(mudancas[0])
    dados = json.loads((staging / "staging.json").read_text(encoding="utf-8"))
    assert dados["aplicado"] is False
    assert staging.is_dir()


def test_dependencias_detectam_mudanca_local(tmp_root):
    settings = Settings(tmp_root)
    settings.preparar_diretorios()
    settings.config_dir.mkdir(parents=True, exist_ok=True)
    arquivo = settings.root / "pyproject.toml"
    arquivo.write_text("[project]\nversion='0.1.0'\n", encoding="utf-8")
    engine = UpdateEngine(settings.banco(), settings)
    assert engine.verificar_dependencias() == []
    arquivo.write_text("[project]\nversion='0.2.0'\n", encoding="utf-8")
    mudancas = engine.verificar_dependencias()
    assert len(mudancas) == 1
    assert mudancas[0]["origem"] == "dependencias"


def test_mudanca_de_contrato_gera_reparo_sem_trocar_build(tmp_root):
    settings = Settings(tmp_root)
    settings.preparar_diretorios()
    db = settings.banco()
    projetos = ProjectManager(db, settings)
    build_engine = BuildEngine(db, settings)
    projeto = projetos.criar("plugin_reparo", "local", "abc123")
    build = build_engine.construir(
        projeto["id"], "1.0.0", "MIT", "adaptador.py",
        {"adaptador.py": b"def executar(): return 1\n"})
    compat = CompatibilityEngine(db, settings)
    atual = {"disponivel": True, "arquivos": {
        "niateck.py": "aaa", "outro.py": "xxx"}, "sha256": "aaa"}
    assert compat.avaliar(projeto["id"], fingerprint=atual)["status"] == "nao_testado"
    alterado = {"disponivel": True, "arquivos": {
        "niateck.py": "bbb", "outro.py": "xxx"}, "sha256": "bbb"}
    rel = compat.avaliar(projeto["id"], fingerprint=alterado)
    assert rel["status"] == "incompativel"
    assert any(item["arquivo"] == "niateck.py" for item in rel["impacto"])
    irrelevante = {"arquivos": {"niateck.py": "aaa", "outro.py": "yyy"}}
    assert compat.impacto(atual, irrelevante) == []

    fila = QueueEngine(db)
    reparos = compat.enfileirar_reparos(fila)
    assert reparos and reparos[0]["phase"] == 30
    assert db.get("builds", build["id"])["status"] == "validado"


def test_importacao_pela_ui_cria_projeto_com_modo(tmp_root, app_qt):
    origem = tmp_root / "origem"
    origem.mkdir()
    (origem / "adapter.py").write_text("def executar(): return 1\n", encoding="utf-8")
    ctx = FactoryContext(Settings(tmp_root))
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    controlador._importar({"origem": str(origem), "nome": "Demo UI", "modo": "seletivo"})
    _processar()
    projetos = ctx.projetos.listar()
    assert len(projetos) == 1
    assert ctx.db.get("projects", projetos[0]["id"])["modo"] == "seletivo"
    janela.ir_para("projects")
    _processar()
    assert janela.pagina("projects").tabela.rowCount() == 1
    janela.close()
    ctx.desligamento.executar()


def test_pausa_e_reordenacao_da_fila(tmp_root, app_qt):
    ctx = FactoryContext(Settings(tmp_root))
    projeto = ctx.projetos.criar("Fila", "local", "abc123")
    primeiro = ctx.fila.enfileirar(projeto["id"], 1, priority=1)
    segundo = ctx.fila.enfileirar(projeto["id"], 2, priority=2)
    assert ctx.fila.iniciar(primeiro["id"], "gui") is not None
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    controlador._pausar_job(primeiro["id"])
    controlador._reordenar_jobs([segundo["id"], primeiro["id"]])
    _processar()
    assert ctx.fila.obter(primeiro["id"])["status"] == "paused"
    assert ctx.fila.obter(segundo["id"])["priority"] > ctx.fila.obter(primeiro["id"])["priority"]
    janela.close()
    ctx.desligamento.executar()


def test_execucao_por_argv_sem_shell(tmp_root):
    QCoreApplication.instance() or QCoreApplication([])
    script = Path(__file__).resolve().parents[1] / "scripts" / "_smoke_argv.py"
    destino = tmp_root / "argv.json"
    assert QProcess_start((sys.executable, str(script), str(destino), "com espaço"))
    for _ in range(100):
        if destino.is_file():
            break
        time.sleep(0.05)
    assert destino.is_file()
    assert json.loads(destino.read_text(encoding="utf-8")) == ["com espaço"]
