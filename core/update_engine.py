# -*- coding: utf-8 -*-
"""Detecção de mudanças na NIA, upstream e dependências.

Somente leitura da NIA e dos repositórios via adaptadores injetados. Nenhuma
mudança é aplicada: ``preparar_staging`` cria apenas metadados em área da
Factory.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from core.security import safe_url
from services.checkpoints import atomic_write_json

__all__ = ["UpdateEngine"]

_CONTRATOS = ("niateck.py", "plugin_sdk.py", "contrato_universal.py", "gestor_plugins.py")


def _como_dict(valor: Any) -> dict:
    if isinstance(valor, dict):
        return valor
    if isinstance(valor, (bytes, bytearray)):
        valor = bytes(valor).decode("utf-8", "replace")
    if isinstance(valor, str):
        try:
            carregado = json.loads(valor)
        except (TypeError, ValueError):
            return {}
        return carregado if isinstance(carregado, dict) else {}
    return {}


def _arquivos(fingerprint: Any) -> dict[str, str]:
    dados = _como_dict(fingerprint)
    arquivos = dados.get("arquivos")
    if isinstance(arquivos, dict):
        return {str(k): str(v) for k, v in arquivos.items()}
    if dados and all(isinstance(v, str) for v in dados.values()):
        return {str(k): str(v) for k, v in dados.items()}
    return {}


class UpdateEngine:
    """Verifica mudanças e prepara staging; nunca aplica nada."""

    def __init__(self, db, settings, nia=None, git=None, github=None):
        self.db = db
        self.settings = settings
        self.nia = nia
        self.git = git
        self.github = github

    def _fingerprint(self) -> dict:
        if self.nia is not None and hasattr(self.nia, "fingerprint"):
            return _como_dict(self.nia.fingerprint())
        arquivos: dict[str, str] = {}
        for nome in _CONTRATOS:
            caminho = self.settings.nia_root / "core" / nome
            if caminho.is_file():
                arquivos[nome] = hashlib.sha256(caminho.read_bytes()).hexdigest()
        return {"arquivos": arquivos}

    def _chave(self, nome: str) -> str | None:
        linha = self.db.query("SELECT valor FROM settings WHERE chave = ?", (nome,))
        return linha[0]["valor"] if linha else None

    def _guardar_chave(self, nome: str, valor: str) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO settings(chave, valor) VALUES (?, ?)", (nome, valor))

    @staticmethod
    def _impacto(antigo: Any, novo: Any) -> list[dict]:
        anterior = _arquivos(antigo)
        atual = _arquivos(novo)
        mudancas: list[dict] = []
        for nome in sorted(set(anterior) | set(atual)):
            if nome not in _CONTRATOS or anterior.get(nome) == atual.get(nome):
                continue
            mudancas.append({
                "arquivo": nome,
                "anterior": anterior.get(nome),
                "atual": atual.get(nome),
            })
        return mudancas

    def verificar_nia(self) -> list[dict]:
        """Compara o contrato atual com a baseline registrada na Factory."""
        atual = self._fingerprint()
        bruto = self._chave("nia_fingerprint_baseline")
        if bruto is None:
            self._guardar_chave(
                "nia_fingerprint_baseline",
                json.dumps(atual, ensure_ascii=False, sort_keys=True))
            return []
        impacto = self._impacto(bruto, atual)
        return [{
            "origem": "nia",
            "arquivo": item["arquivo"],
            "anterior": item["anterior"],
            "atual": item["atual"],
            "tipo": "modificado",
            "acao": "revisar",
        } for item in impacto]

    def verificar_upstream(self) -> list[dict]:
        """Pede fetch Somente leitura ao adaptador injetado; sem pull automático."""
        if self.git is None or not hasattr(self.git, "fetch"):
            return []
        mudancas: list[dict] = []
        for url in self.settings.upstream_urls or []:
            segura = safe_url(url)
            bruto = self.git.fetch(segura) or {}
            info = bruto if isinstance(bruto, dict) else {"alteracoes": [str(bruto)]}
            revisao = info.get("revisao")
            for alteracao in info.get("alteracoes") or []:
                if isinstance(alteracao, dict):
                    arquivo = str(alteracao.get("arquivo") or alteracao.get("nome") or "")
                    tipo = str(alteracao.get("tipo") or "modificado")
                else:
                    arquivo = str(alteracao)
                    tipo = "modificado"
                mudancas.append({
                    "origem": "upstream",
                    "url": segura,
                    "revisao": revisao,
                    "arquivo": arquivo,
                    "tipo": tipo,
                    "acao": "preparar_staging",
                })
        return mudancas

    def verificar_dependencias(self) -> list[dict]:
        """Compara baseline local de dependências (sem rede e sem instalação)."""
        caminho = Path(self.settings.root) / "pyproject.toml"
        atual = hashlib.sha256(caminho.read_bytes()).hexdigest() if caminho.is_file() else ""
        anterior = self._chave("deps_baseline")
        if anterior is None:
            self._guardar_chave("deps_baseline", atual)
            return []
        if anterior == atual:
            return []
        return [{
            "origem": "dependencias",
            "tipo": "modificado",
            "anterior": anterior,
            "atual": atual,
            "acao": "revisar",
        }]

    def preparar_staging(self, mudanca: dict) -> Path:
        """Cria pasta de staging com metadados; nada é aplicado."""
        if not isinstance(mudanca, dict):
            raise ValueError("mudança deve ser um dicionário")
        origem = str(mudanca.get("origem") or "desconhecida")
        arquivo = str(mudanca.get("arquivo") or "")
        revisao = str(mudanca.get("revisao") or "")
        semente = f"{origem}|{arquivo}|{revisao}"
        nome = "staging-" + hashlib.sha256(semente.encode("utf-8")).hexdigest()[:12]
        destino = self.settings.workspaces_dir / "_staging" / nome
        destino.mkdir(parents=True, exist_ok=True)
        atomic_write_json(destino / "staging.json", {
            "origem": origem,
            "arquivo": arquivo,
            "revisao": revisao,
            "acao": mudanca.get("acao") or "preparado",
            "aplicado": False,
        })
        return destino
