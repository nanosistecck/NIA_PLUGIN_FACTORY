from __future__ import annotations

import logging

from app.config import Settings
from app.lifecycle import Desligamento, InstanciaUnica
from app.logging_setup import configurar_logs


def test_settings_load_save_roundtrip(tmp_root):
    s = Settings.load(tmp_root)
    s.opencode_cmd = "opencode"
    s.theme = "light"
    s.save()
    again = Settings.load(tmp_root)
    assert again.theme == "light"
    assert again.database_path == tmp_root / "database" / "factory.sqlite"


def test_settings_prepara_diretorios(tmp_root):
    s = Settings(tmp_root)
    s.preparar_diretorios()
    assert s.workspaces_dir.is_dir()
    assert s.builds_dir.is_dir()
    assert s.logs_dir.is_dir()


def test_banco_e_migrado(tmp_root):
    s = Settings(tmp_root)
    banco = s.banco()
    assert banco.user_version == 1
    assert banco.get("projects", "ausente") is None
    banco.close()


def test_logs_redactam_segredos(tmp_root):
    logger = configurar_logs(tmp_root / "logs")
    logger.info("token ghp_abcdefghijklmnopqrstuvwxyz e Bearer abcdef1234567890")
    for handler in logger.handlers:
        handler.flush()
    texto = (tmp_root / "logs" / "factory.log").read_text(encoding="utf-8")
    assert "ghp_abcdefghijklmnopqrstuvwxyz" not in texto
    assert "abcdef1234567890" not in texto
    assert "[REDACTED]" in texto
    logger.handlers.clear()


def test_instancia_unica(tmp_root):
    primeira = InstanciaUnica(tmp_root / "factory.lock")
    assert primeira.adquirir() is True
    segunda = InstanciaUnica(tmp_root / "factory.lock")
    assert segunda.adquirir() is False
    primeira.liberar()
    assert segunda.adquirir() is True
    segunda.liberar()


def test_desligamento_ordem_inversa(tmp_root):
    ordem = []
    d = Desligamento()
    d.registrar(lambda: ordem.append("primeiro"))
    d.registrar(lambda: ordem.append("segundo"))
    d.solicitar()
    assert d.solicitado is True
    d.executar()
    assert ordem == ["segundo", "primeiro"]
