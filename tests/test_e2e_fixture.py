# -*- coding: utf-8 -*-
"""Fluxo ponta a ponta com fixture .niateck, sem instalação em produção."""
from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

from app.bootstrap import FactoryContext
from app.config import Settings

RAIZ = Path(__file__).resolve().parents[1]
CAMINHO_SDK = RAIZ.parent / "core" / "niateck.py"


def _sdk_real():
    especificacao = importlib.util.spec_from_file_location("nia_e2e_niateck", CAMINHO_SDK)
    assert especificacao is not None and especificacao.loader is not None
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def _fingerprint_nia() -> dict[str, str]:
    raiz = RAIZ.parent / "core"
    return {
        nome: hashlib.sha256((raiz / nome).read_bytes()).hexdigest()
        for nome in ("niateck.py", "gestor_plugins.py", "plugin_sdk.py",
                     "contrato_universal.py")
    }


def test_fluxo_completo_com_fixture_e_sdk_real(tmp_root):
    antes = _fingerprint_nia()
    settings = Settings(tmp_root)
    settings.nia_root = RAIZ.parent  # NIA real, somente leitura
    ctx = FactoryContext(settings)

    projeto = ctx.projetos.criar("plugin_e2e", "local", "abc12345")
    build = ctx.builds.construir(
        projeto["id"], "1.0.0", "MIT", "adaptador.py",
        {"adaptador.py": b"def executar():\n    return 42\n"})
    assert build["ok"] is True

    validacao = ctx.builds.validar(build["caminho"])
    real = _sdk_real().inspecionar(build["caminho"])
    assert validacao["ok"] is True
    assert real.ok is True
    assert real.manifest["id"] == build["plugin_id"]

    instalacao = ctx.plugins.instalar_experimental(build["id"])
    assert instalacao["sucesso"] is True
    pacote = (settings.builds_dir / "experimental" / build["plugin_id"] /
              "pacote.niateck")
    assert pacote.is_file()
    assert ctx.builds.hash(pacote) == build["sha256"]
    assert ctx.recovery.verificar_integridade()["ok"] is True
    assert _fingerprint_nia() == antes, "a NIA pai não pode ser alterada"
    ctx.desligamento.executar()
