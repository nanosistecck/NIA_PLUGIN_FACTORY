from __future__ import annotations

import json
import sqlite3

import pytest

from core.models import Build, Event, Job, Project, ValidationError
from core.security import SecurityError, build_argv, ensure_within, redact, safe_url
from services.checkpoints import FileLock, atomic_write_json
from services.database import Database


# ---------- models ----------

def test_project_accepts_schema_version_1():
    p = Project(id="p1", name="Demo", repository="local", revision="abc123", status="pending")
    assert p.schema_version == 1
    assert p.name == "Demo"


def test_project_rejects_wrong_schema_version():
    with pytest.raises(ValidationError):
        Project(id="p1", name="Demo", repository="local", revision="a", status="pending",
                schema_version=2)


def test_project_rejects_invalid_id():
    with pytest.raises(ValidationError):
        Project(id="../p1", name="Demo", repository="local", revision="a", status="pending")


def test_build_requires_semver_and_sha256():
    with pytest.raises(ValidationError):
        Build(id="b1", plugin_id="p1", version="1.0", sha256="abc", status="pending")
    b = Build(id="b1", plugin_id="p1", version="1.0.0", sha256="a" * 64, status="pending")
    assert b.version == "1.0.0"


def test_event_id_is_unique_value_object():
    e1 = Event(event_id="e1", type="unit.started", payload={"phase": 1})
    e2 = Event(event_id="e1", type="unit.started", payload={"phase": 1})
    assert e1.event_id == e2.event_id
    assert e1.type == "unit.started"


def test_job_priority_bounds():
    with pytest.raises(ValidationError):
        Job(id="j1", project_id="p1", phase=1, priority=99)
    assert Job(id="j1", project_id="p1", phase=1, priority=5).priority == 5


# ---------- security ----------

def test_ensure_within_rejects_traversal(tmp_root):
    with pytest.raises(SecurityError):
        ensure_within(tmp_root, tmp_root / ".." / "segredo.txt")


def test_ensure_within_accepts_child(tmp_root):
    alvo = ensure_within(tmp_root, tmp_root / "ok" / "arquivo.txt")
    assert alvo.parent.parent == tmp_root.resolve()


def test_ensure_within_rejects_reparse_point(tmp_root, monkeypatch):
    import core.security as sec

    alvo = tmp_root / "link"
    alvo.mkdir()
    monkeypatch.setattr(sec.os.path, "islink", lambda p: True)
    with pytest.raises(SecurityError):
        ensure_within(tmp_root, alvo)


def test_safe_url_rejects_credentials_and_non_http():
    with pytest.raises(SecurityError):
        safe_url("https://user:pass@example.com/repo.git")
    with pytest.raises(SecurityError):
        safe_url("file:///C:/secret")
    assert safe_url("https://github.com/org/repo.git").startswith("https://")


def test_build_argv_is_argument_list_not_shell():
    argv = build_argv("opencode", ["--version"], cwd=r"C:\temp\com espaço")
    assert isinstance(argv, tuple)
    assert argv[0] == "opencode"
    assert "--version" in argv
    assert all(isinstance(a, str) for a in argv)


def test_redact_removes_tokens():
    texto = "Authorization: Bearer abcdef1234567890 e ghp_abcdefghijklmnopqrstuvwxyz"
    limpo = redact(texto)
    assert "abcdef1234567890" not in limpo
    assert "ghp_abcdefghijklmnopqrstuvwxyz" not in limpo


# ---------- database ----------

def test_migrate_creates_all_tables(tmp_root):
    db = Database(tmp_root / "factory.sqlite")
    db.migrate()
    tabelas = set(db.query("SELECT name FROM sqlite_master WHERE type='table'") and
                  [r["name"] for r in db.query("SELECT name FROM sqlite_master WHERE type='table'")])
    esperado = {"projects", "repositories", "capabilities", "jobs", "job_steps", "sessions",
                "events", "builds", "versions", "compatibility", "test_runs", "deployments",
                "settings", "notifications", "audit_log", "schema_meta"}
    assert esperado <= tabelas


def test_insert_and_get_project(tmp_root):
    db = Database(tmp_root / "f.sqlite")
    db.migrate()
    pid = db.insert("projects", {"id": "p1", "name": "Demo", "repository": "local",
                                 "revision": "abc", "status": "pending", "schema_version": 1})
    assert db.get("projects", pid)["name"] == "Demo"
    assert pid == "p1"


def test_foreign_keys_are_enforced(tmp_root):
    db = Database(tmp_root / "f.sqlite")
    db.migrate()
    with pytest.raises(sqlite3.IntegrityError):
        db.insert("jobs", {"id": "j1", "project_id": "inexistente", "phase": 1,
                           "priority": 5, "status": "pending"})


def test_backup_produces_queryable_copy(tmp_root):
    db = Database(tmp_root / "f.sqlite")
    db.migrate()
    db.insert("projects", {"id": "p1", "name": "Demo", "repository": "local",
                           "revision": "a", "status": "pending", "schema_version": 1})
    destino = tmp_root / "backup.sqlite"
    db.backup(destino)
    copia = Database(destino)
    assert copia.get("projects", "p1")["name"] == "Demo"


def test_migrate_is_idempotent(tmp_root):
    db = Database(tmp_root / "f.sqlite")
    db.migrate()
    db.migrate()
    assert db.user_version == 2


# ---------- checkpoints ----------

def test_atomic_write_json_survives_reader(tmp_root):
    destino = tmp_root / "CHECKPOINT.json"
    atomic_write_json(destino, {"phase": 2, "status": "passed"})
    assert json.loads(destino.read_text(encoding="utf-8"))["phase"] == 2
    assert not list(tmp_root.glob("*.tmp"))


def test_migracao_v2_adiciona_modo_a_banco_v1(tmp_root):
    db = Database(tmp_root / "v1.sqlite")
    db.migrate()
    db.execute("PRAGMA user_version = 1")
    db.execute("ALTER TABLE projects DROP COLUMN modo")
    assert "modo" not in {c["name"] for c in db.query("PRAGMA table_info(projects)")}
    db.migrate()
    colunas = {c["name"] for c in db.query("PRAGMA table_info(projects)")}
    assert "modo" in colunas
    assert db.user_version == 2


def test_file_lock_is_exclusive_and_releases(tmp_root):
    caminho = tmp_root / "project.lock"
    lock = FileLock(caminho)
    lock.acquire()
    outra = FileLock(caminho)
    assert outra.acquire(timeout=0) is False
    lock.release()
    assert outra.acquire(timeout=0) is True
    outra.release()
