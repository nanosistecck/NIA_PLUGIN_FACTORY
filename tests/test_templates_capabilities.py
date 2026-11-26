from __future__ import annotations

from core.capability_extractor import ExtratorCapacidades
from core.template_engine import TemplateEngine


def test_template_gera_estrutura(tmp_root):
    destino = tmp_root / "plugin_demo"
    resultado = TemplateEngine().gerar(
        destino, project_id="plugin_demo", nome="Demo", repositorio="local", revisao="abc123")
    assert (destino / "PROJECT.json").is_file()
    assert (destino / "planning" / "MASTER_PLAN.md").is_file()
    assert (destino / "state" / "CHECKPOINT.json").is_file()
    assert resultado["projeto"]["id"] == "plugin_demo"


def test_template_e_idempotente_e_preserva_edicao(tmp_root):
    destino = tmp_root / "plugin_demo"
    engine = TemplateEngine()
    engine.gerar(destino, project_id="plugin_demo", nome="Demo",
                 repositorio="local", revisao="abc123")
    alvo = destino / "planning" / "MASTER_PLAN.md"
    alvo.write_text("alteração do usuário", encoding="utf-8")
    segunda = engine.gerar(destino, project_id="plugin_demo", nome="Demo",
                           repositorio="local", revisao="abc123")
    assert alvo.read_text(encoding="utf-8") == "alteração do usuário"
    assert "planning/MASTER_PLAN.md" in segunda["preservados"]
    assert "PROJECT.json" in segunda["preservados"]


def test_extrator_registra_suportadas_e_nao_suportadas(tmp_root):
    pacote = tmp_root / "plugin"
    pacote.mkdir()
    (pacote / "adapter.py").write_text(
        "import json\n\n"
        "@capability\ndef executar():\n    return 1\n\n"
        "def auxiliar():\n    return 2\n",
        encoding="utf-8")
    relatorio = ExtratorCapacidades(tmp_root).extrair(pacote)
    assert [c["id"] for c in relatorio.capacidades] == ["executar"]
    assert any(o["id"] == "auxiliar" for o in relatorio.omitidas)
    assert "json" in relatorio.dependencias
    assert relatorio.completo is False


def test_extrator_rejeita_fora_da_raiz(tmp_root):
    import pytest
    from core.security import SecurityError

    with pytest.raises(SecurityError):
        ExtratorCapacidades(tmp_root).extrair(tmp_root.parent / "fora.py")
