# -*- coding: utf-8 -*-
"""Geração idempotente da estrutura de um plugin a partir dos templates locais.

Arquivos existentes nunca são sobrescritos; a intenção é registrada para auditoria.
"""
from __future__ import annotations

import json
from pathlib import Path

from core.security import ensure_within
from services.checkpoints import atomic_write_json

__all__ = ["TemplateEngine"]


class TemplateEngine:
    def __init__(self, raiz_templates: Path | None = None):
        self.raiz = Path(raiz_templates or Path(__file__).resolve().parents[1] / "templates")

    def gerar(self, destino: Path, *, project_id: str, nome: str, repositorio: str,
              revisao: str) -> dict:
        origem = ensure_within(self.raiz, self.raiz / "plugin_project")
        alvo = ensure_within(Path(destino).resolve().parent, Path(destino))
        alvo.mkdir(parents=True, exist_ok=True)

        criados: list[str] = []
        preservados: list[str] = []
        for item in sorted(origem.rglob("*")):
            relativo = item.relative_to(origem).as_posix()
            if item.is_dir():
                (alvo / relativo).mkdir(parents=True, exist_ok=True)
                continue
            # PROJECT.json é gerado abaixo com os dados reais, nunca copiado com REPLACE.
            if item.name in (".gitkeep", "PROJECT.json"):
                continue
            novo = ensure_within(alvo, alvo / relativo)
            if novo.exists():
                preservados.append(relativo)
                continue
            novo.parent.mkdir(parents=True, exist_ok=True)
            novo.write_bytes(item.read_bytes())
            criados.append(relativo)

        projeto = alvo / "PROJECT.json"
        if not projeto.exists():
            atomic_write_json(projeto, {
                "schema_version": 1,
                "id": project_id,
                "name": nome,
                "repository": repositorio,
                "revision": revisao,
                "status": "pending",
            })
            criados.append("PROJECT.json")
        else:
            preservados.append("PROJECT.json")

        checkpoint = alvo / "state" / "CHECKPOINT.json"
        if not checkpoint.exists():
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_json(checkpoint, {
                "schema_version": 1, "phase": 0, "unit": "template",
                "status": "pending", "next_action": "preparar prompt inicial",
            })
            criados.append("state/CHECKPOINT.json")
        else:
            preservados.append("state/CHECKPOINT.json")

        return {
            "destino": str(alvo), "criados": criados, "preservados": preservados,
            "projeto": json.loads(projeto.read_text(encoding="utf-8")),
        }
