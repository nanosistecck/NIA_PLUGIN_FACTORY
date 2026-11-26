from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import pytest
from PyQt6.QtWidgets import QApplication

import ui.main_window as modulo_janela
from app.bootstrap import FactoryContext
from app.config import Settings
from ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app_qt():
    return QApplication.instance() or QApplication([])


def test_layout_1280_sem_recorte_e_sidebar_expandida(tmp_root, app_qt, monkeypatch):
    monkeypatch.setattr(modulo_janela, "_CONFIG_PATH", tmp_root / "ui.ini")
    ctx = FactoryContext(Settings(tmp_root))
    janela = MainWindow(ctx)
    janela.resize(1280, 720)
    app_qt.processEvents()
    assert janela.width() == 1280
    assert janela.sidebar.colapsado is False
    assert janela.minimumWidth() <= 960
    janela.close()
    ctx.desligamento.executar()


def test_tema_e_geometria_persistem(tmp_root, app_qt, monkeypatch):
    caminho = tmp_root / "ui.ini"
    monkeypatch.setattr(modulo_janela, "_CONFIG_PATH", caminho)
    ctx = FactoryContext(Settings(tmp_root))
    primeira = MainWindow(ctx)
    primeira.definir_tema("light")
    primeira.resize(1100, 700)
    primeira.close()
    segunda = MainWindow(ctx)
    assert segunda.tema == "light"
    # A geometria é restaurada dentro da área útil da tela (offscreen é menor).
    valor = segunda._config.value("geometry")
    assert hasattr(valor, "isEmpty") and not valor.isEmpty()
    assert segunda.width() >= segunda.minimumWidth()
    segunda.close()
    ctx.desligamento.executar()


def test_colapso_automatico_abaixo_de_1100(tmp_root, app_qt, monkeypatch):
    monkeypatch.setattr(modulo_janela, "_CONFIG_PATH", tmp_root / "ui.ini")
    ctx = FactoryContext(Settings(tmp_root))
    janela = MainWindow(ctx)
    janela.show()
    app_qt.processEvents()
    janela.resize(1000, 640)
    app_qt.processEvents()
    assert janela.sidebar.colapsado is True
    janela.resize(1400, 900)
    app_qt.processEvents()
    assert janela.sidebar.colapsado is False
    janela.close()
    ctx.desligamento.executar()
