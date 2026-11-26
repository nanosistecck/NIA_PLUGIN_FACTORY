# -*- coding: utf-8 -*-
"""Paridade entre o validador da Factory e o SDK real da NIA (somente leitura)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile

import pytest

from services.validation import ValidadorPacote

RAIZ_FACTORY = Path(__file__).resolve().parents[1]
CAMINHO_SDK = RAIZ_FACTORY.parent / "core" / "niateck.py"


def _sdk_real():
    """Carrega o inspetor real da NIA sob nome isolado, sem tocar no `core` da Factory."""
    especificacao = importlib.util.spec_from_file_location("nia_niateck_real", CAMINHO_SDK)
    assert especificacao is not None and especificacao.loader is not None
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def _pacote(destino: Path, *, manifest=None, upstream=None, arquivos=None) -> Path:
    manifest = dict(manifest or {
        "api": 1, "versao": "1.0.0", "id": "plugin_teste", "nome": "Teste",
        "licenca": "MIT", "adaptador": "adaptador.py",
    })
    upstream = dict(upstream or {
        "origem": "local", "repositorio": "https://github.com/org/repo.git",
        "revisao": "abc123",
    })
    arquivos = dict(arquivos or {"adaptador.py": b"def executar(): return 1\n"})
    manifest["hashes"] = {n: hashlib.sha256(d).hexdigest() for n, d in arquivos.items()}
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
        zf.writestr("upstream.json", json.dumps(upstream, ensure_ascii=False))
        for nome, dados in arquivos.items():
            zf.writestr(nome, dados)
    return destino


@pytest.fixture(scope="module")
def sdk():
    if not CAMINHO_SDK.is_file():
        pytest.skip("SDK real da NIA não disponível neste ambiente")
    return _sdk_real()


def test_validador_aceita_pacote_que_o_sdk_real_aceita(tmp_path, sdk):
    pacote = _pacote(tmp_path / "valido.niateck")
    factory = ValidadorPacote().validar(pacote)
    real = sdk.inspecionar(pacote)
    assert factory.ok is True
    assert real.ok is True
    assert factory.manifest["id"] == real.manifest["id"] == "plugin_teste"


@pytest.mark.parametrize("mutacao", [
    {"api": 2},
    {"licenca": ""},
    {"versao": "1.0"},
    {"id": "../invalido"},
    {"assinatura": "abc"},
])
def test_validador_rejeita_o_mesmo_que_o_sdk_real(tmp_path, sdk, mutacao):
    manifest = {
        "api": 1, "versao": "1.0.0", "id": "plugin_teste", "nome": "Teste",
        "licenca": "MIT", "adaptador": "adaptador.py",
    }
    manifest.update(mutacao)
    pacote = _pacote(tmp_path / f"invalido_{list(mutacao)[0]}.niateck", manifest=manifest)
    factory = ValidadorPacote().validar(pacote)
    real = sdk.inspecionar(pacote)
    assert factory.ok is False
    assert real.ok is False


def test_traversal_e_rejeitado_por_ambos(tmp_path, sdk):
    destino = tmp_path / "traversal.niateck"
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("../fora.txt", "x")
    assert ValidadorPacote().validar(destino).ok is False
    assert sdk.inspecionar(destino).ok is False
