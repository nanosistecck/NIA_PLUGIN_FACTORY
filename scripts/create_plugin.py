# -*- coding: utf-8 -*-
"""Cria um projeto de plugin e gera um pacote .niateck válido (sem instalar).

Uso:
    python scripts/create_plugin.py --nome meu_plugin --versao 1.0.0 --licenca MIT
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from app.bootstrap import FactoryContext  # noqa: E402
from app.config import Settings  # noqa: E402
from core.template_engine import TemplateEngine  # noqa: E402

ADAPTADOR = '''# -*- coding: utf-8 -*-
"""Adaptador inicial do plugin. Substitua pelo código real."""


def capacidades():
    return {"executar": "Executa o plugin"}


def executar(contexto=None):
    return {"ok": True, "resultado": "plugin inicial"}
'''


def _id_para(nome: str) -> str:
    bruto = re.sub(r"[^a-z0-9]+", "_", nome.lower()).strip("_")[:64] or "plugin"
    if not bruto[0].isalpha():
        bruto = "plugin_" + bruto
    return bruto[:64]


def main() -> int:
    parser = argparse.ArgumentParser(description="Cria projeto e pacote .niateck")
    parser.add_argument("--nome", required=True)
    parser.add_argument("--versao", default="1.0.0")
    parser.add_argument("--licenca", default="MIT")
    parser.add_argument("--root", help="raiz alternativa da Factory")
    args = parser.parse_args()

    raiz = Path(args.root).resolve() if args.root else RAIZ
    ctx = FactoryContext(Settings.load(raiz))
    identificador = _id_para(args.nome)

    existente = next((p for p in ctx.projetos.listar()
                      if p["id"] == identificador or p["name"] == args.nome), None)
    projeto = existente or ctx.projetos.criar(
        nome=args.nome, origem="local", revisao="inicial", modo="integral")

    workspace = ctx.settings.workspaces_dir / projeto["id"]
    scaffold = TemplateEngine().gerar(
        workspace, project_id=projeto["id"], nome=args.nome,
        repositorio="local", revisao="inicial")
    (workspace / "adaptador.py").write_text(ADAPTADOR, encoding="utf-8")

    build = ctx.builds.construir(
        projeto["id"], args.versao, args.licenca, "adaptador.py",
        {"adaptador.py": (workspace / "adaptador.py").read_bytes()})

    relatorio = ctx.builds.validar(build["caminho"])
    resultado = {
        "projeto": projeto["id"],
        "workspace": str(workspace),
        "pacote": build["caminho"],
        "sha256": build["sha256"],
        "validacao": "ok" if relatorio["ok"] else relatorio["motivos"],
        "estrutura_criada": len(scaffold["criados"]),
        "estrutura_preservada": len(scaffold["preservados"]),
        "instalacao_na_nia": "indisponivel (NIA em adaptacao)",
    }
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    ctx.desligamento.executar()
    return 0 if relatorio["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
