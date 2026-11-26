# -*- coding: utf-8 -*-
"""Versão SemVer, provenance e restauração em staging.

Nenhuma versão é publicada ou instalada: ``restaurar_em_staging`` apenas copia
o artefato para área isolada da Factory.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import shutil

from core.models import validar_id

__all__ = ["VersionEngine"]

_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_MAJOR = ("breaking", "incompativel", "incompatível", "quebra", "remover", "remove ", "major")
_MINOR = ("nova", "novo", "adicionar", "adiciona", "feature", "capacidade", "minor")


def _interpretar_provenance(valor: object) -> object:
    if not isinstance(valor, str):
        return valor
    try:
        return json.loads(valor)
    except (TypeError, ValueError):
        return valor


class VersionEngine:
    """Propõe e registra versões com provenance verificável."""

    def __init__(self, db, settings):
        self.db = db
        self.settings = settings

    @staticmethod
    def propor(atual: str, mudancas: list[str]) -> str:
        """Sugere a próxima versão SemVer a partir das mudanças descritas."""
        if not isinstance(atual, str) or not _SEMVER.fullmatch(atual):
            raise ValueError(f"versão atual inválida: {atual!r}")
        relatos = [str(item) for item in (mudancas or [])]
        texto = " ".join(relatos).lower()
        mayor, minor, patch = (int(p) for p in atual.split("."))
        if any(chave in texto for chave in _MAJOR):
            return f"{mayor + 1}.0.0"
        if any(chave in texto for chave in _MINOR):
            return f"{mayor}.{minor + 1}.0"
        return f"{mayor}.{minor}.{patch + 1}"

    def registrar(self, build_id: str, versao: str, provenance: object) -> dict:
        """Registra a versão de um build existente com sua provenance."""
        if not isinstance(versao, str) or not _SEMVER.fullmatch(versao):
            raise ValueError(f"versão inválida: {versao!r}")
        build = self.db.get("builds", build_id)
        if build is None:
            raise ValueError("build inexistente")
        identificador = f"v_{build_id}_{versao.replace('.', '_')}"[:64]
        if not validar_id(identificador):
            raise ValueError("identificador de versão inválido")
        texto = provenance if isinstance(provenance, str) else json.dumps(
            provenance, ensure_ascii=False, sort_keys=True, default=str)
        registro = {
            "build_id": build_id,
            "plugin_id": build["plugin_id"],
            "version": versao,
            "provenance": texto,
        }
        if self.db.get("versions", identificador) is None:
            self.db.insert("versions", {"id": identificador, **registro})
        else:
            self.db.update("versions", identificador, registro)
        linha = self.db.get("versions", identificador) or {**registro, "id": identificador}
        return {**linha, "provenance": _interpretar_provenance(linha.get("provenance"))}

    def historico(self, plugin_id: str) -> list[dict]:
        """Histórico de versões do plugin, com provenance interpretada."""
        linhas = self.db.query(
            "SELECT * FROM versions WHERE plugin_id = ? ORDER BY created_at DESC",
            (plugin_id,))
        return [{**linha, "provenance": _interpretar_provenance(linha.get("provenance"))}
                for linha in linhas]

    def restaurar_em_staging(self, version_id: str) -> Path:
        """Copia o artefato da versão para staging (nunca instala)."""
        versao = self.db.get("versions", version_id)
        if versao is None:
            raise ValueError("versão inexistente")
        build = self.db.get("builds", versao.get("build_id") or "")
        if build is None:
            raise ValueError("build da versão inexistente")
        origem = self.settings.builds_dir / f"{build['id']}.niateck"
        if not origem.is_file():
            raise ValueError("artefato da versão ausente")
        pasta = self.settings.workspaces_dir / "_staging" / f"versao-{version_id}"
        pasta.mkdir(parents=True, exist_ok=True)
        destino = pasta / origem.name
        shutil.copy2(origem, destino)
        return destino
