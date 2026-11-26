# -*- coding: utf-8 -*-
"""Matriz de compatibilidade e impacto de mudanças no contrato da NIA.

A NIA é sempre somente leitura: o fingerprint é calculado por hash de
arquivos, sem importar ou executar código do pai. O status ``nao_testado`` é
distinto de ``compativel``.
"""
from __future__ import annotations

import hashlib
import json
import platform
from typing import Any

__all__ = ["CompatibilityEngine"]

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


class CompatibilityEngine:
    """Avalia plugins contra o contrato real da NIA e enfileira reparos."""

    def __init__(self, db, settings, nia=None):
        self.db = db
        self.settings = settings
        self.nia = nia

    def _fingerprint_local(self) -> dict:
        arquivos: dict[str, str] = {}
        for nome in _CONTRATOS:
            caminho = self.settings.nia_root / "core" / nome
            if caminho.is_file():
                arquivos[nome] = hashlib.sha256(caminho.read_bytes()).hexdigest()
        resumo = hashlib.sha256()
        for nome in sorted(arquivos):
            resumo.update(f"{nome}:{arquivos[nome]}\n".encode("utf-8"))
        return {
            "disponivel": bool(arquivos),
            "arquivos": arquivos,
            "sha256": resumo.hexdigest(),
        }

    def fingerprint(self) -> dict:
        """Fingerprint de somente leitura do contrato instalado na NIA."""
        if self.nia is not None and hasattr(self.nia, "fingerprint"):
            dados = _como_dict(self.nia.fingerprint())
            arquivos = _arquivos(dados)
            resumo = dados.get("sha256")
            if not isinstance(resumo, str):
                resumo = hashlib.sha256(
                    "".join(f"{k}:{arquivos[k]}\n" for k in sorted(arquivos)).encode("utf-8")
                ).hexdigest()
            return {
                "disponivel": bool(dados.get("disponivel", bool(arquivos))),
                "arquivos": arquivos,
                "sha256": resumo,
            }
        return self._fingerprint_local()

    def impacto(self, fingerprint_antigo: Any, fingerprint_novo: Any) -> list[dict]:
        """Lista apenas mudanças relevantes ao contrato do plugin."""
        antigo = _arquivos(fingerprint_antigo)
        novo = _arquivos(fingerprint_novo)
        mudancas: list[dict] = []
        for nome in sorted(set(antigo) | set(novo)):
            if nome not in _CONTRATOS:
                continue
            anterior = antigo.get(nome)
            atual = novo.get(nome)
            if anterior == atual:
                continue
            if anterior is None:
                tipo = "adicionado"
            elif atual is None:
                tipo = "removido"
            else:
                tipo = "modificado"
            mudancas.append({
                "arquivo": nome,
                "tipo": tipo,
                "anterior": anterior,
                "atual": atual,
            })
        return mudancas

    def matriz(self) -> list[dict]:
        """Estado registrado por plugin / SDK / sistema / dependências."""
        return self.db.query("SELECT * FROM compatibility ORDER BY avaliado_em DESC")

    def _salvar(self, plugin_id: str, fingerprint: dict, sistema: str,
                deps_hash: str | None, status: str) -> None:
        identificador = "cmp_" + hashlib.sha256(
            f"{plugin_id}|{sistema}".encode("utf-8")).hexdigest()[:12]
        dados = {
            "plugin_id": plugin_id,
            "sdk_fingerprint": json.dumps(fingerprint, ensure_ascii=False, sort_keys=True),
            "os": sistema,
            "deps_hash": str(deps_hash or ""),
            "status": status,
        }
        if self.db.get("compatibility", identificador) is None:
            self.db.insert("compatibility", {"id": identificador, **dados})
        else:
            self.db.update("compatibility", identificador, dados)

    def avaliar(self, plugin_id: str, *, fingerprint: dict | None = None,
                sistema: str | None = None, deps_hash: str | None = None) -> dict:
        """Avalia um plugin; nunca modifica a NIA nem instala nada."""
        atual = fingerprint if fingerprint is not None else self.fingerprint()
        sistema = sistema or platform.system()
        registros = self.db.query(
            "SELECT * FROM compatibility WHERE plugin_id = ?", (plugin_id,))
        if not registros:
            self._salvar(plugin_id, atual, sistema, deps_hash, "nao_testado")
            return {
                "plugin_id": plugin_id,
                "status": "nao_testado",
                "motivos": ["sem registro prévio de compatibilidade"],
                "impacto": [],
                "sistema": sistema,
            }

        registro = registros[-1]
        impacto = self.impacto(registro.get("sdk_fingerprint"), atual)
        motivos = [f"{item['arquivo']}: {item['tipo']}" for item in impacto]
        status = "compativel"
        if impacto:
            status = "incompativel"
        if deps_hash is not None and registro.get("deps_hash") and \
                str(registro["deps_hash"]) != str(deps_hash):
            status = "incompativel"
            motivos.append("dependências alteradas")
        self._salvar(plugin_id, atual, sistema, deps_hash, status)
        return {
            "plugin_id": plugin_id,
            "status": status,
            "motivos": motivos,
            "impacto": impacto,
            "sistema": sistema,
        }

    def enfileirar_reparos(self, queue) -> list[dict]:
        """Enfileira trabalhos de reparo via fila injetada (sem execução local)."""
        if queue is None or not hasattr(queue, "enfileirar"):
            return []
        resultados: list[dict] = []
        for linha in self.db.query(
                "SELECT * FROM compatibility WHERE status = 'incompativel'"):
            resultados.append(queue.enfileirar(linha["plugin_id"], 30, 5))
        return resultados
