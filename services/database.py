# -*- coding: utf-8 -*-
"""SQLite operacional: migrações transacionais, WAL, FKs e backup consistente.

A fila de execução vive aqui (tabela ``jobs`` com leases); o progresso técnico
vive nos arquivos de estado do agente. Nenhum SQL é montado com entrada de
usuário sem validação de identificador.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import sqlite3
from typing import Any, Iterator

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

_TABELAS = frozenset({
    "projects", "repositories", "capabilities", "jobs", "job_steps", "sessions",
    "events", "builds", "versions", "compatibility", "test_runs", "deployments",
    "settings", "notifications", "audit_log", "schema_meta",
})

_SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_meta (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    repository TEXT NOT NULL,
    revision TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    modo TEXT NOT NULL DEFAULT 'integral',
    schema_version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS repositories (
    id TEXT PRIMARY KEY,
    origem TEXT NOT NULL,
    revisao TEXT NOT NULL,
    ultima_revisao TEXT,
    tamanho INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL DEFAULT 'imported',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS capabilities (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'detectada',
    schema_version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    phase INTEGER NOT NULL,
    priority INTEGER NOT NULL DEFAULT 5,
    status TEXT NOT NULL DEFAULT 'pending',
    worker TEXT,
    lease_until TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS job_steps (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    progress REAL NOT NULL DEFAULT 0,
    detalhes TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
    opencode_session_id TEXT,
    pid INTEGER,
    workspace TEXT,
    state TEXT NOT NULL DEFAULT 'iniciada',
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    type TEXT NOT NULL,
    payload TEXT,
    timestamp TEXT,
    ingested_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS builds (
    id TEXT PRIMARY KEY,
    plugin_id TEXT NOT NULL,
    version TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    tamanho INTEGER NOT NULL DEFAULT 0,
    sdk_fingerprint TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    schema_version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS versions (
    id TEXT PRIMARY KEY,
    build_id TEXT REFERENCES builds(id) ON DELETE SET NULL,
    plugin_id TEXT NOT NULL,
    version TEXT NOT NULL,
    provenance TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS compatibility (
    id TEXT PRIMARY KEY,
    plugin_id TEXT NOT NULL,
    sdk_fingerprint TEXT NOT NULL,
    os TEXT NOT NULL,
    deps_hash TEXT,
    status TEXT NOT NULL DEFAULT 'nao_testado',
    avaliado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS test_runs (
    id TEXT PRIMARY KEY,
    job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
    build_id TEXT REFERENCES builds(id) ON DELETE SET NULL,
    comando TEXT NOT NULL,
    saida TEXT,
    codigo INTEGER,
    resultado TEXT NOT NULL,
    criado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS deployments (
    id TEXT PRIMARY KEY,
    build_id TEXT NOT NULL REFERENCES builds(id) ON DELETE CASCADE,
    destino TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'preparado',
    backup TEXT,
    criado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS settings (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    nivel TEXT NOT NULL,
    mensagem TEXT NOT NULL,
    lido INTEGER NOT NULL DEFAULT 0,
    criado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    acao TEXT NOT NULL,
    alvo TEXT,
    detalhes TEXT,
    criado_em TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE INDEX IF NOT EXISTS idx_jobs_status_priority ON jobs(status, priority);
CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp);
CREATE INDEX IF NOT EXISTS idx_builds_plugin ON builds(plugin_id);
CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
CREATE INDEX IF NOT EXISTS idx_capabilities_project ON capabilities(project_id);
"""


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    """Conexão de longa duração com operações auxiliares seguras."""

    def __init__(self, caminho: os.PathLike[str] | str):
        self.path = Path(caminho)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False, timeout=30)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        if self.path.name != ":memory:":
            try:
                self._conn.execute("PRAGMA journal_mode = WAL")
            except sqlite3.DatabaseError:
                pass

    @property
    def connection(self) -> sqlite3.Connection:
        return self._conn

    @property
    def user_version(self) -> int:
        return int(self._conn.execute("PRAGMA user_version").fetchone()[0])

    def migrate(self) -> None:
        """Aplica o esquema de forma idempotente e registra a versão."""
        with self._conn:
            self._conn.executescript(_SCHEMA)
            colunas = {linha["name"] for linha in
                       self._conn.execute("PRAGMA table_info(projects)").fetchall()}
            if "modo" not in colunas:
                self._conn.execute(
                    "ALTER TABLE projects ADD COLUMN modo TEXT NOT NULL DEFAULT 'integral'")
            self._conn.execute(
                "INSERT OR REPLACE INTO schema_meta(chave, valor) VALUES (?, ?)",
                ("schema", "2"),
            )
            self._conn.execute("PRAGMA user_version = 2")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._conn:
            yield self._conn

    @staticmethod
    def _identificador(valor: str, *, tabela: bool = False) -> str:
        permitido = _TABELAS if tabela else None
        if not isinstance(valor, str) or not _IDENT.fullmatch(valor):
            raise ValueError(f"identificador SQL inválido: {valor!r}")
        if permitido is not None and valor not in permitido:
            raise ValueError(f"tabela não permitida: {valor!r}")
        return valor

    def insert(self, tabela: str, dados: dict[str, Any]) -> str:
        tabela = self._identificador(tabela, tabela=True)
        colunas = [self._identificador(c) for c in dados]
        valores = [dados[c] for c in colunas]
        marcadores = ",".join("?" for _ in colunas)
        sql = f"INSERT INTO {tabela} ({','.join(colunas)}) VALUES ({marcadores})"
        with self._conn:
            self._conn.execute(sql, valores)
        return str(dados.get("id", self._conn.execute("SELECT last_insert_rowid()").fetchone()[0]))

    def get(self, tabela: str, identificador: str) -> dict[str, Any] | None:
        tabela = self._identificador(tabela, tabela=True)
        linha = self._conn.execute(
            f"SELECT * FROM {tabela} WHERE id = ?", (identificador,)).fetchone()
        return dict(linha) if linha is not None else None

    def update(self, tabela: str, identificador: str, dados: dict[str, Any]) -> bool:
        tabela = self._identificador(tabela, tabela=True)
        colunas = [self._identificador(c) for c in dados]
        if not colunas:
            return False
        atribuicoes = ",".join(f"{c} = ?" for c in colunas)
        with self._conn:
            cur = self._conn.execute(
                f"UPDATE {tabela} SET {atribuicoes} WHERE id = ?",
                [*[dados[c] for c in colunas], identificador],
            )
        return cur.rowcount > 0

    def query(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        return [dict(linha) for linha in self._conn.execute(sql, params).fetchall()]

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        with self._conn:
            return self._conn.execute(sql, params)

    def ingest_event(self, event_id: str, tipo: str, payload: str = "{}",
                     timestamp: str | None = None) -> bool:
        """Ingestão idempotente: devolve False se o evento já existia."""
        with self._conn:
            existe = self._conn.execute(
                "SELECT 1 FROM events WHERE event_id = ?", (event_id,)).fetchone()
            if existe:
                return False
            self._conn.execute(
                "INSERT INTO events(event_id, type, payload, timestamp, ingested_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (event_id, tipo, payload, timestamp or _agora(), _agora()),
            )
        return True

    def backup(self, destino: os.PathLike[str] | str) -> Path:
        """Backup consistente usando a API online do SQLite."""
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(destino)) as copia:
            self._conn.backup(copia)
        return destino

    def close(self) -> None:
        self._conn.close()
