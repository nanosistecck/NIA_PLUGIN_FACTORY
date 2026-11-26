# -*- coding: utf-8 -*-
"""Fila operacional em SQLite: prioridade, um job ativo por projeto, leases.

Claim e recuperação usam ``BEGIN IMMEDIATE`` para serializar a transição de
estado. Texto externo (motivo de falha/erro do worker) é sanitizado com
``redact`` antes de ser persistido.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from threading import RLock
from typing import Any
from uuid import uuid4

from core.models import Job, validar_id
from core.security import redact

__all__ = ["QueueEngine"]

LEASE_SEGUNDOS = 300
_STATUS_ATIVOS = ("running", "paused")
_STATUS_TERMINAIS = ("concluido", "falhou", "cancelado")
_RESULTADOS = frozenset({"passed", "failed", "skipped"})
_TRAVA = RLock()


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _expiracao() -> str:
    instante = datetime.fromisoformat(_agora()) + timedelta(seconds=LEASE_SEGUNDOS)
    return instante.isoformat(timespec="seconds")


def _id_ou_erro(identificador: Any) -> str:
    if not isinstance(identificador, str) or not validar_id(identificador):
        raise ValueError("identificador inválido")
    return identificador


def _worker_ou_erro(worker: Any) -> str:
    if not isinstance(worker, str) or not worker.strip():
        raise ValueError("worker obrigatório")
    return worker.strip()


class QueueEngine:
    """Fila de jobs com leases e recuperação de jobs órfãos."""

    def __init__(self, db: Any):
        self.db = db

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def enfileirar(self, project_id: str, phase: int, priority: int = 5) -> dict[str, Any]:
        identificador = _id_ou_erro(project_id)
        for nome, valor in (("phase", phase), ("priority", priority)):
            if not isinstance(valor, int) or isinstance(valor, bool):
                raise ValueError(f"{nome} inválido")
        modelo = Job(id="job_temp", project_id=identificador, phase=phase,
                     priority=priority, status="pending")
        if self.db.get("projects", identificador) is None:
            raise ValueError("projeto inexistente")

        with _TRAVA:
            with self.db.transaction() as conn:
                anterior = conn.execute(
                    "SELECT * FROM jobs WHERE project_id = ? AND phase = ? "
                    "AND status IN ('pending','running','paused') "
                    "ORDER BY rowid LIMIT 1", (identificador, modelo.phase)
                ).fetchone()
                if anterior is not None:
                    return dict(anterior)

                novo = f"job_{uuid4().hex[:12]}"
                while conn.execute("SELECT 1 FROM jobs WHERE id = ?", (novo,)).fetchone():
                    novo = f"job_{uuid4().hex[:12]}"
                agora = _agora()
                conn.execute(
                    "INSERT INTO jobs(id, project_id, phase, priority, status, attempts, "
                    "created_at, updated_at) VALUES (?, ?, ?, ?, 'pending', 0, ?, ?)",
                    (novo, identificador, modelo.phase, modelo.priority, agora, agora))
            return self.obter(novo)

    def claim(self, worker: str, phases: list[int] | tuple[int, ...] | None = None
              ) -> dict[str, Any] | None:
        identidade = _worker_ou_erro(worker)
        filtros: tuple[int, ...] = ()
        if phases is not None:
            if isinstance(phases, (str, bytes)):
                raise ValueError("fase inválida")
            filtros = tuple(phases)
            if not filtros:
                return None
            if any(not isinstance(f, int) or isinstance(f, bool) or not 1 <= f <= 32
                   for f in filtros):
                raise ValueError("fase inválida")

        with _TRAVA:
            with self.db.transaction() as conn:
                conn.execute("BEGIN IMMEDIATE")
                sql = (
                    "SELECT j.* FROM jobs j WHERE j.status = 'pending' AND NOT EXISTS "
                    "(SELECT 1 FROM jobs a WHERE a.project_id = j.project_id "
                    "AND a.status IN ('running','paused'))"
                )
                parametros: list[Any] = []
                if filtros:
                    sql += f" AND j.phase IN ({','.join('?' for _ in filtros)})"
                    parametros.extend(filtros)
                sql += " ORDER BY j.priority DESC, j.rowid ASC"
                linha = conn.execute(sql, tuple(parametros)).fetchone()
                if linha is None:
                    return None
                alterado = conn.execute(
                    "UPDATE jobs SET status = 'running', worker = ?, lease_until = ?, "
                    "attempts = attempts + 1, updated_at = ? "
                    "WHERE id = ? AND status = 'pending'",
                    (identidade, _expiracao(), _agora(), linha["id"]))
                if alterado.rowcount == 0:
                    return None
                return dict(conn.execute("SELECT * FROM jobs WHERE id = ?",
                                         (linha["id"],)).fetchone())

    def iniciar(self, job_id: str, worker: str) -> dict[str, Any] | None:
        """Inicia um job específico, respeitando um ativo por workspace."""
        identificador = _id_ou_erro(job_id)
        identidade = _worker_ou_erro(worker)
        with _TRAVA:
            with self.db.transaction() as conn:
                conn.execute("BEGIN IMMEDIATE")
                linha = conn.execute(
                    "SELECT * FROM jobs WHERE id = ? AND status = 'pending'",
                    (identificador,)).fetchone()
                if linha is None:
                    return None
                ocupado = conn.execute(
                    "SELECT 1 FROM jobs WHERE project_id = ? "
                    "AND status IN ('running','paused')",
                    (linha["project_id"],)).fetchone()
                if ocupado is not None:
                    return None
                alterado = conn.execute(
                    "UPDATE jobs SET status = 'running', worker = ?, lease_until = ?, "
                    "attempts = attempts + 1, updated_at = ? "
                    "WHERE id = ? AND status = 'pending'",
                    (identidade, _expiracao(), _agora(), identificador))
                if alterado.rowcount == 0:
                    return None
                return dict(conn.execute(
                    "SELECT * FROM jobs WHERE id = ?", (identificador,)).fetchone())

    def heartbeat(self, job_id: str, worker: str) -> bool:
        identificador = _id_ou_erro(job_id)
        identidade = _worker_ou_erro(worker)
        with _TRAVA:
            agora = _agora()
            cur = self.db.execute(
                "UPDATE jobs SET lease_until = ?, updated_at = ? "
                "WHERE id = ? AND status = 'running' AND worker = ? AND lease_until > ?",
                (_expiracao(), agora, identificador, identidade, agora))
            return cur.rowcount > 0

    def concluir(self, job_id: str, resultado: str = "passed") -> bool:
        identificador = _id_ou_erro(job_id)
        if resultado not in _RESULTADOS:
            raise ValueError("resultado inválido")
        status = "falhou" if resultado == "failed" else "concluido"
        with _TRAVA:
            with self.db.transaction() as conn:
                alterado = conn.execute(
                    "UPDATE jobs SET status = ?, lease_until = NULL, updated_at = ? "
                    "WHERE id = ? AND status NOT IN ('concluido','falhou','cancelado')",
                    (status, _agora(), identificador))
                if alterado.rowcount == 0:
                    return False
                conn.execute(
                    "INSERT OR REPLACE INTO job_steps(id, job_id, name, status, progress, "
                    "detalhes) VALUES (?, ?, 'resultado', ?, 1.0, '{}')",
                    (f"step_{identificador}_resultado", identificador, resultado))
            return True

    def falhar(self, job_id: str, motivo: str) -> bool:
        identificador = _id_ou_erro(job_id)
        if not isinstance(motivo, str):
            raise ValueError("motivo inválido")
        seguro = redact(motivo)
        with _TRAVA:
            with self.db.transaction() as conn:
                alterado = conn.execute(
                    "UPDATE jobs SET status = 'falhou', lease_until = NULL, updated_at = ? "
                    "WHERE id = ? AND status NOT IN ('concluido','falhou','cancelado')",
                    (_agora(), identificador))
                if alterado.rowcount == 0:
                    return False
                conn.execute(
                    "INSERT OR REPLACE INTO job_steps(id, job_id, name, status, progress, "
                    "detalhes) VALUES (?, ?, 'erro', 'falhou', 0, ?)",
                    (f"step_{identificador}_erro", identificador, seguro))
            return True

    def reordenar(self, ids: list[str]) -> int:
        """Reordena jobs pendentes; o primeiro da lista recebe maior prioridade."""
        if not isinstance(ids, (list, tuple)):
            raise ValueError("ids inválidos")
        validados = [_id_ou_erro(str(item)) for item in ids]
        if len(set(validados)) != len(validados):
            raise ValueError("ids duplicados")
        total = len(validados)
        with _TRAVA:
            with self.db.transaction() as conn:
                for indice, identificador in enumerate(validados):
                    conn.execute(
                        "UPDATE jobs SET priority = ?, updated_at = ? "
                        "WHERE id = ? AND status = 'pending'",
                        (total - indice, _agora(), identificador))
        return total

    def cancelar(self, job_id: str) -> bool:
        return self._transicionar(job_id, "cancelado", terminais=True)

    def solicitar_pausa(self, job_id: str) -> bool:
        identificador = _id_ou_erro(job_id)
        with _TRAVA:
            cur = self.db.execute(
                "UPDATE jobs SET status = 'paused', updated_at = ? "
                "WHERE id = ? AND status = 'running'", (_agora(), identificador))
            return cur.rowcount > 0

    def recuperar_expirados(self) -> int:
        with _TRAVA:
            with self.db.transaction() as conn:
                conn.execute("BEGIN IMMEDIATE")
                agora = _agora()
                cur = conn.execute(
                    "UPDATE jobs SET status = 'pending', worker = NULL, lease_until = NULL, "
                    "updated_at = ? WHERE status IN ('running','paused') "
                    "AND lease_until IS NOT NULL AND lease_until < ?", (agora, agora))
                return cur.rowcount

    def listar(self, project_id: str | None = None) -> list[dict[str, Any]]:
        if project_id is None:
            return self.db.query("SELECT * FROM jobs ORDER BY priority DESC, rowid")
        return self.db.query(
            "SELECT * FROM jobs WHERE project_id = ? ORDER BY priority DESC, rowid",
            (_id_ou_erro(project_id),))

    def obter(self, job_id: str) -> dict[str, Any] | None:
        """Leitura auxiliar de um job pelo identificador validado."""
        return self.db.get("jobs", _id_ou_erro(job_id))

    # ------------------------------------------------------------------
    # internos
    # ------------------------------------------------------------------

    def _transicionar(self, job_id: str, status: str, *, terminais: bool) -> bool:
        identificador = _id_ou_erro(job_id)
        clausula = "" if terminais else " AND status NOT IN ('concluido','falhou','cancelado')"
        with _TRAVA:
            cur = self.db.execute(
                f"UPDATE jobs SET status = ?, lease_until = NULL, updated_at = ? "
                f"WHERE id = ?{clausula}", (status, _agora(), identificador))
            return cur.rowcount > 0
