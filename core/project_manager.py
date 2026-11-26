# -*- coding: utf-8 -*-
"""Gestão de projetos: IDs únicos, workspace isolado, lock e exclusão confirmada.

Toda persistência passa pelo ``Database`` injetado; nenhuma função executa
subprocessos. A exclusão exige confirmação literal e remove o workspace após
validá-lo contra a raiz configurada.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import shutil
import sqlite3
from typing import Any

from core.models import Capability, Project, validar_id
from core.paths import workspace_para
from core.security import ensure_within
from services.checkpoints import FileLock

__all__ = ["ProjectManager"]

_MODOS = frozenset({"integral", "seletivo", "analise"})
_CONFIRMACAO = "EXCLUIR"


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(valor: Any) -> str:
    texto = re.sub(r"[^a-z0-9]+", "_", str(valor or "").lower()).strip("_")[:64].strip("_")
    if not texto:
        return "projeto"
    if not texto[0].isalpha():
        texto = "p_" + texto
    return texto[:64].rstrip("_") or "projeto"


def _id_ou_erro(identificador: Any) -> str:
    if not isinstance(identificador, str) or not validar_id(identificador):
        raise ValueError("identificador inválido")
    return identificador


class ProjectManager:
    """Domínio de projetos da Factory."""

    def __init__(self, db: Any, settings: Any):
        self.db = db
        self.settings = settings

    # ------------------------------------------------------------------
    # auxiliares
    # ------------------------------------------------------------------

    def _novo_id(self, base: str, tabela: str) -> str:
        candidato = base
        indice = 2
        while self.db.get(tabela, candidato) is not None:
            sufixo = f"_{indice}"
            candidato = base[:64 - len(sufixo)] + sufixo
            indice += 1
        return candidato

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def criar(self, nome: str, origem: str, revisao: str,
              modo: str = "integral") -> dict[str, Any]:
        if not isinstance(nome, str) or not nome.strip():
            raise ValueError("nome obrigatório")
        if not isinstance(origem, str) or not origem.strip():
            raise ValueError("origem obrigatória")
        if not isinstance(revisao, str) or not revisao.strip():
            raise ValueError("revisão obrigatória")
        if modo not in _MODOS:
            raise ValueError("modo desconhecido")

        base = _slug(nome)
        for _ in range(8):
            identificador = self._novo_id(base, "projects")
            modelo = Project(id=identificador, name=nome.strip(),
                             repository=origem.strip(), revision=revisao.strip(),
                             status="pending", schema_version=1)
            dados = modelo.model_dump()
            dados["modo"] = modo
            try:
                self.db.insert("projects", dados)
                break
            except sqlite3.IntegrityError:
                base = identificador
        else:
            raise RuntimeError("não foi possível gerar identificador único")

        workspace = workspace_para(self.settings, identificador)
        workspace.mkdir(parents=True, exist_ok=True)
        return self.obter(identificador)

    def listar(self, status: str | None = None) -> list[dict[str, Any]]:
        if status is not None and (not isinstance(status, str) or not status.strip()):
            raise ValueError("status inválido")
        if status is None:
            return self.db.query("SELECT * FROM projects ORDER BY created_at, id")
        return self.db.query("SELECT * FROM projects WHERE status = ? ORDER BY created_at, id",
                             (status,))

    def obter(self, id: str) -> dict[str, Any] | None:
        return self.db.get("projects", _id_ou_erro(id))

    def arquivar(self, id: str) -> bool:
        return self.db.update("projects", _id_ou_erro(id),
                              {"status": "arquivado", "updated_at": _agora()})

    def excluir(self, id: str, confirmacao: str) -> bool:
        identificador = _id_ou_erro(id)
        if not isinstance(confirmacao, str) or confirmacao != _CONFIRMACAO:
            return False

        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM projects WHERE id = ?", (identificador,))
            if cur.rowcount == 0:
                return False

        workspace = workspace_para(self.settings, identificador)
        alvo = ensure_within(self.settings.root, workspace)
        if alvo.is_dir() and not alvo.is_symlink():
            shutil.rmtree(alvo, ignore_errors=True)
        return True

    def lock(self, id: str) -> FileLock:
        identificador = _id_ou_erro(id)
        return FileLock(Path(self.settings.config_dir) / "locks" / f"{identificador}.lock")

    def workspace(self, id: str) -> Path:
        alvo = workspace_para(self.settings, _id_ou_erro(id))
        alvo.mkdir(parents=True, exist_ok=True)
        return alvo

    def registrar_capacidade(self, id: str, capability: dict[str, Any]) -> dict[str, Any]:
        identificador = _id_ou_erro(id)
        if self.db.get("projects", identificador) is None:
            raise ValueError("projeto inexistente")
        if not isinstance(capability, dict):
            raise ValueError("capacidade inválida")

        descricao = capability.get("description")
        fonte = capability.get("source")
        if not isinstance(descricao, str) or not descricao.strip():
            raise ValueError("descrição obrigatória")
        if not isinstance(fonte, str) or not fonte.strip():
            raise ValueError("fonte obrigatória")
        descricao, fonte = descricao.strip(), fonte.strip()

        fornecido = capability.get("id")
        if isinstance(fornecido, str) and validar_id(fornecido):
            existente = self.db.get("capabilities", fornecido)
            if existente is not None:
                return existente
            identificador_capacidade = fornecido
        else:
            parecidos = self.db.query(
                "SELECT * FROM capabilities WHERE project_id = ? AND description = ? "
                "AND source = ? ORDER BY id LIMIT 1", (identificador, descricao, fonte))
            if parecidos:
                return parecidos[0]
            identificador_capacidade = self._novo_id(_slug(f"{fonte}_{descricao}"),
                                                      "capabilities")

        status = capability.get("status", "detectada")
        modelo = Capability(id=identificador_capacidade, project_id=identificador,
                            description=descricao, source=fonte, status=status,
                            schema_version=1)
        self.db.insert("capabilities", modelo.model_dump())
        return self.obter_capacidade(identificador_capacidade)

    def obter_capacidade(self, capability_id: str) -> dict[str, Any]:
        """Auxiliar de leitura; devolve a linha persistida da capacidade."""
        return self.db.get("capabilities", _id_ou_erro(capability_id))
