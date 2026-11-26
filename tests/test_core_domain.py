# -*- coding: utf-8 -*-
"""Testes do domínio A: paths, projetos, repositórios e fila.

Escritos antes da implementação (TDD): a primeira execução deve falhar apenas
porque os módulos ``core.paths``, ``core.project_manager``,
``core.repository_manager`` e ``core.queue_engine`` ainda não existem.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import threading
import time
from pathlib import Path

import pytest

from app.config import Settings
from core.models import validar_id
from core.security import SecurityError, ensure_within
from services.database import Database

from core.paths import staging_para, validar_caminho_local, workspace_para
from core.project_manager import ProjectManager
from core.queue_engine import QueueEngine
from core.repository_manager import RepositoryManager


# ---------------------------------------------------------------------------
# Fixtures e auxiliares
# ---------------------------------------------------------------------------

@pytest.fixture
def settings(tmp_root: Path) -> Settings:
    cfg = Settings(tmp_root)
    cfg.preparar_diretorios()
    return cfg


@pytest.fixture
def db(settings: Settings):
    banco = Database(settings.database_path)
    banco.migrate()
    yield banco
    banco.close()


@pytest.fixture
def projetos(db: Database, settings: Settings) -> ProjectManager:
    return ProjectManager(db, settings)


@pytest.fixture
def fila(db: Database) -> QueueEngine:
    return QueueEngine(db)


class GitFalso:
    """Adaptador injetado em testes: registra chamadas, nunca toca subprocesso."""

    def __init__(self, *, falhar_com: str | None = None, revisao: str = "a" * 40):
        self.falhar_com = falhar_com
        self.revisao = revisao
        self.clones: list[tuple] = []
        self.fetches: list = []

    def clone(self, url: str, destino, revision=None, **kwargs):
        if self.falhar_com:
            raise RuntimeError(self.falhar_com)
        self.clones.append((url, Path(destino), revision, kwargs))
        destino = Path(destino)
        destino.mkdir(parents=True, exist_ok=True)
        (destino / "README.md").write_text("fixture local\n", encoding="utf-8")
        return True

    def fetch(self, caminho):
        if self.falhar_com:
            raise RuntimeError(self.falhar_com)
        self.fetches.append(Path(caminho))
        return True

    def rev_parse(self, caminho, ref="HEAD"):
        return self.revisao

    def diff(self, a, b):
        return {"ahead": 1, "behind": 0}

    def status(self, caminho):
        return "limpo"


class Relogio:
    """Relógio controlado para testar leases sem sleeps longos."""

    def __init__(self):
        self.agora = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __call__(self) -> str:
        return self.agora.isoformat(timespec="seconds")

    def avancar(self, segundos: int) -> None:
        self.agora += timedelta(seconds=segundos)


def _relogio(monkeypatch) -> Relogio:
    relogio = Relogio()
    monkeypatch.setattr("core.queue_engine._agora", relogio)
    return relogio


def _repositorio_local(tmp_root: Path, nome: str = "plugin_fixture") -> Path:
    origem = tmp_root / nome
    origem.mkdir(parents=True, exist_ok=True)
    (origem / "plugin.py").write_text("VALOR = 1\n", encoding="utf-8")
    return origem


# ---------------------------------------------------------------------------
# core.paths
# ---------------------------------------------------------------------------

def test_workspace_para_fica_dentro_da_raiz_e_id_valido(settings: Settings):
    alvo = workspace_para(settings, "meu_projeto")
    assert ensure_within(settings.root, alvo) == alvo
    assert alvo.parent == settings.workspaces_dir
    assert alvo.name == "meu_projeto"


@pytest.mark.parametrize("identificador", ["../projeto", "Projeto", "", "a" * 65, "a-b"])
def test_workspace_para_rejeita_id_invalido(settings: Settings, identificador: str):
    with pytest.raises(ValueError):
        workspace_para(settings, identificador)


def test_staging_para_fica_dentro_de_repositories(settings: Settings):
    alvo = staging_para(settings, "repo_um")
    assert ensure_within(settings.root, alvo) == alvo
    assert alvo.name == "staging"
    assert alvo.parent.parent == settings.repositories_dir


def test_validar_caminho_local_aceita_caminho_interno():
    raiz = Path(__file__).resolve().parents[1]
    alvo = validar_caminho_local(raiz / "README.md")
    assert alvo == (raiz / "README.md").resolve()


def test_validar_caminho_local_exige_permissao_para_fora_da_raiz(tmp_root: Path):
    externo = _repositorio_local(tmp_root)
    with pytest.raises(SecurityError):
        validar_caminho_local(externo)
    assert validar_caminho_local(externo, permitir_fora=True) == externo.resolve()


def test_validar_caminho_local_rejeita_travessia_mesmo_com_permissao(tmp_root: Path):
    externo = _repositorio_local(tmp_root)
    with pytest.raises(SecurityError):
        validar_caminho_local(externo / ".." / "segredo", permitir_fora=True)


def test_validar_caminho_local_rejeita_reparse_point(tmp_root: Path, monkeypatch):
    externo = _repositorio_local(tmp_root)
    monkeypatch.setattr("core.paths.os.path.islink", lambda _p: True)
    with pytest.raises(SecurityError):
        validar_caminho_local(externo, permitir_fora=True)


def test_validar_caminho_local_rejeita_tipo_invalido():
    with pytest.raises(SecurityError):
        validar_caminho_local(None)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# core.project_manager
# ---------------------------------------------------------------------------

def test_criar_projeto_gera_ids_unicos_e_workspaces_separados(projetos: ProjectManager,
                                                               settings: Settings):
    primeiro = projetos.criar("Plugin Demo", "repo_um", "abc123")
    segundo = projetos.criar("Plugin Demo", "repo_um", "abc123")
    assert primeiro["id"] != segundo["id"]
    assert validar_id(primeiro["id"]) and validar_id(segundo["id"])
    assert primeiro["name"] == "Plugin Demo"
    assert primeiro["repository"] == "repo_um"
    assert primeiro["revision"] == "abc123"
    assert primeiro["status"] == "pending"
    assert projetos.workspace(primeiro["id"]) != projetos.workspace(segundo["id"])
    assert projetos.workspace(primeiro["id"]).is_dir()


def test_criar_projeto_rejeita_campos_vazios_e_modo_desconhecido(projetos: ProjectManager):
    for kwargs in ({"nome": "", "origem": "repo", "revisao": "a"},
                   {"nome": "Demo", "origem": "", "revisao": "a"},
                   {"nome": "Demo", "origem": "repo", "revisao": ""},
                   {"nome": "Demo", "origem": "repo", "revisao": "a", "modo": "perigoso"}):
        with pytest.raises(ValueError):
            projetos.criar(**kwargs)


def test_projeto_persiste_modo(projetos: ProjectManager, db: Database, settings: Settings):
    projeto = projetos.criar("Demo", "local", "abc123", modo="seletivo")
    assert db.get("projects", projeto["id"])["modo"] == "seletivo"
    assert ProjectManager(db, settings).obter(projeto["id"])["modo"] == "seletivo"


def test_listar_filtra_por_status(projetos: ProjectManager):
    ativo = projetos.criar("Ativo", "repo", "a")
    arquivado = projetos.criar("Arquivado", "repo", "a")
    projetos.arquivar(arquivado["id"])
    assert {p["id"] for p in projetos.listar()} == {ativo["id"], arquivado["id"]}
    assert [p["id"] for p in projetos.listar(status="arquivado")] == [arquivado["id"]]


def test_obter_valida_id_e_devolve_none_para_inexistente(projetos: ProjectManager):
    with pytest.raises(ValueError):
        projetos.obter("../../projeto")
    assert projetos.obter("inexistente") is None
    criado = projetos.criar("Demo", "repo", "a")
    assert projetos.obter(criado["id"])["id"] == criado["id"]


def test_arquivar_e_idempotente(projetos: ProjectManager):
    criado = projetos.criar("Demo", "repo", "a")
    assert projetos.arquivar(criado["id"]) is True
    assert projetos.arquivar(criado["id"]) is True
    assert projetos.obter(criado["id"])["status"] == "arquivado"


def test_excluir_exige_confirmacao_exata(projetos: ProjectManager):
    criado = projetos.criar("Demo", "repo", "a")
    for confirmacao in ("", "excluir", "EXCLUIR ", "EXCLUIR\n", True):
        assert projetos.excluir(criado["id"], confirmacao) is False  # type: ignore[arg-type]
        assert projetos.obter(criado["id"]) is not None
    assert projetos.excluir(criado["id"], "EXCLUIR") is True
    assert projetos.obter(criado["id"]) is None


def test_excluir_cascateia_jobs_e_capacidades_e_remove_workspace(
        projetos: ProjectManager, fila: QueueEngine, settings: Settings, db: Database):
    criado = projetos.criar("Demo", "repo", "a")
    workspace = projetos.workspace(criado["id"])
    job = fila.enfileirar(criado["id"], 1)
    projetos.registrar_capacidade(criado["id"], {"id": "cap1", "description": "d",
                                                  "source": "repo"})
    assert projetos.excluir(criado["id"], "EXCLUIR") is True
    assert db.get("jobs", job["id"]) is None
    assert db.get("capabilities", "cap1") is None
    assert not workspace.exists()


def test_lock_e_recuperacao_de_lock_orflao(projetos: ProjectManager, db: Database,
                                            settings: Settings):
    criado = projetos.criar("Demo", "repo", "a")
    primeiro = projetos.lock(criado["id"])
    assert primeiro.acquire(timeout=0) is True
    assert primeiro.possui is True
    segundo = projetos.lock(criado["id"])
    assert segundo.acquire(timeout=0) is False

    # Simula processo morto: PID inexistente e timestamp antigo.
    primeiro.caminho.write_text(json.dumps({"pid": 999999, "criado": time.time() - 10000}),
                                encoding="utf-8")
    terceiro = projetos.lock(criado["id"])
    assert terceiro.acquire(timeout=1) is True
    terceiro.release()
    assert terceiro.possui is False
    primeiro.release()


def test_registrar_capacidade_e_idempotente(projetos: ProjectManager, db: Database):
    criado = projetos.criar("Demo", "repo", "a")
    dados = {"id": "cap_teste", "description": "Detecção de entrada", "source": "repo"}
    primeiro = projetos.registrar_capacidade(criado["id"], dados)
    segundo = projetos.registrar_capacidade(criado["id"], dados)
    assert primeiro == segundo
    assert primeiro["project_id"] == criado["id"]
    assert db.get("capabilities", "cap_teste")["description"] == "Detecção de entrada"
    with pytest.raises(ValueError):
        projetos.registrar_capacidade("inexistente", dados)


# ---------------------------------------------------------------------------
# core.repository_manager
# ---------------------------------------------------------------------------

def _repositorios(db: Database, settings: Settings, git=None) -> RepositoryManager:
    return RepositoryManager(db, settings, git=git)


def test_importar_local_fixa_revisao_e_preenche_staging(tmp_root: Path, db: Database,
                                                         settings: Settings):
    origem = _repositorio_local(tmp_root)
    registro = _repositorios(db, settings).importar_local(origem)
    assert validar_id(registro["id"])
    assert len(registro["revisao"]) == 64
    assert registro["ultima_revisao"] == registro["revisao"]
    destino = staging_para(settings, registro["id"])
    assert (destino / "plugin.py").read_text(encoding="utf-8") == "VALOR = 1\n"
    assert db.get("repositories", registro["id"])["origem"] == str(origem.resolve())


def test_importar_local_e_idempotente(tmp_root: Path, db: Database, settings: Settings):
    origem = _repositorio_local(tmp_root)
    gestor = _repositorios(db, settings)
    primeiro = gestor.importar_local(origem)
    segundo = gestor.importar_local(origem)
    assert primeiro["id"] == segundo["id"]
    assert primeiro["revisao"] == segundo["revisao"]
    assert len(gestor.listar()) == 1


def test_importar_local_rejeita_travessia_e_conteudo_inseguro(tmp_root: Path, db: Database,
                                                               settings: Settings,
                                                               monkeypatch):
    gestor = _repositorios(db, settings)
    origem = _repositorio_local(tmp_root)
    with pytest.raises(SecurityError):
        gestor.importar_local(origem / ".." / "fora")
    monkeypatch.setattr("core.repository_manager.os.path.islink", lambda _p: True)
    with pytest.raises(SecurityError):
        gestor.importar_local(origem)
    assert gestor.listar() == []


def test_importar_local_respeita_quota_de_arquivos(tmp_root: Path, db: Database,
                                                    settings: Settings):
    origem = tmp_root / "muitos_arquivos"
    origem.mkdir(parents=True)
    for indice in range(205):
        (origem / f"f{indice:03}.txt").write_text("x", encoding="utf-8")
    with pytest.raises(SecurityError):
        _repositorios(db, settings).importar_local(origem)


def test_importar_url_rejeita_credenciais_e_schemas(db: Database, settings: Settings):
    gestor = _repositorios(db, settings, git=GitFalso())
    with pytest.raises(SecurityError):
        gestor.importar_url("https://user:pass@example.com/repo.git")
    with pytest.raises(SecurityError):
        gestor.importar_url("file:///C:/segredo")
    assert gestor.listar() == []


def test_importar_url_sem_adaptador_falha_fechado(db: Database, settings: Settings):
    with pytest.raises(RuntimeError):
        _repositorios(db, settings).importar_url("https://example.com/repo.git")
    assert _repositorios(db, settings).listar() == []


def test_importar_url_usa_adaptador_injetado_sem_hooks_ou_submodulos(db: Database,
                                                                     settings: Settings):
    git = GitFalso()
    registro = _repositorios(db, settings, git).importar_url(
        "https://example.com/org/repo.git")
    assert validar_id(registro["id"])
    assert registro["revisao"] == "a" * 40
    assert len(git.clones) == 1
    url, destino, revisao, kwargs = git.clones[0]
    assert url == "https://example.com/org/repo.git"
    assert ensure_within(settings.root, destino) == destino
    assert revisao is None
    assert not any("hook" in k.lower() or "submodule" in k.lower() for k in kwargs)
    assert (destino / "README.md").is_file()


def test_erro_do_adaptador_e_sanitizado(db: Database, settings: Settings):
    segredo = "ghp_" + "a" * 30
    git = GitFalso(falhar_com=f"clone falhou: {segredo}")
    with pytest.raises(RuntimeError) as exc:
        _repositorios(db, settings, git).importar_url("https://example.com/repo.git")
    assert segredo not in str(exc.value)
    assert "[REDACTED]" in str(exc.value)


def test_fetch_mantem_revisao_fixada_e_atualiza_ultima(db: Database, settings: Settings):
    git = GitFalso(revisao="b" * 40)
    gestor = _repositorios(db, settings, git)
    registro = gestor.importar_url("https://example.com/repo.git")
    assert registro["revisao"] == "b" * 40
    git.revisao = "c" * 40
    atualizado = gestor.fetch(registro["id"])
    assert atualizado["revisao"] == "b" * 40
    assert atualizado["ultima_revisao"] == "c" * 40
    assert len(git.fetches) == 1


def test_fetch_rejeita_id_invalido(db: Database, settings: Settings):
    with pytest.raises(ValueError):
        _repositorios(db, settings, GitFalso()).fetch("../repo")


def test_comparar_detecta_divergencia_apos_fetch(db: Database, settings: Settings):
    git = GitFalso()
    gestor = _repositorios(db, settings, git)
    registro = gestor.importar_url("https://example.com/repo.git")
    assert gestor.comparar(registro["id"])["alterado"] is False
    git.revisao = "d" * 40
    gestor.fetch(registro["id"])
    comparacao = gestor.comparar(registro["id"])
    assert comparacao["alterado"] is True
    assert comparacao["revisao"] != comparacao["ultima_revisao"]


def test_limpar_nao_utilizados_preserva_repo_em_uso(tmp_root: Path, db: Database,
                                                     settings: Settings,
                                                     projetos: ProjectManager):
    origem = _repositorio_local(tmp_root)
    usado = _repositorios(db, settings).importar_local(origem)
    livre = _repositorios(db, settings, GitFalso()).importar_url(
        "https://example.com/livre.git")
    projetos.criar("Demo", usado["id"], usado["revisao"])
    assert _repositorios(db, settings).limpar_nao_utilizados() == 1
    assert db.get("repositories", usado["id"]) is not None
    assert db.get("repositories", livre["id"]) is None
    assert staging_para(settings, usado["id"]).is_dir()
    assert not staging_para(settings, livre["id"]).exists()


# ---------------------------------------------------------------------------
# core.queue_engine
# ---------------------------------------------------------------------------

def test_enfileirar_valida_parametros_e_projeto(fila: QueueEngine, projetos: ProjectManager):
    with pytest.raises(ValueError):
        fila.enfileirar("../projeto", 1)
    with pytest.raises(ValueError):
        fila.enfileirar("inexistente", 1)
    criado = projetos.criar("Demo", "repo", "a")
    for fase in (0, 33, "1"):
        with pytest.raises(ValueError):
            fila.enfileirar(criado["id"], fase)  # type: ignore[arg-type]
    for prioridade in (-1, 11):
        with pytest.raises(ValueError):
            fila.enfileirar(criado["id"], 1, priority=prioridade)


def test_enfileirar_idempotente_por_projeto_e_fase(fila: QueueEngine,
                                                    projetos: ProjectManager):
    criado = projetos.criar("Demo", "repo", "a")
    primeiro = fila.enfileirar(criado["id"], 2, priority=7)
    segundo = fila.enfileirar(criado["id"], 2, priority=7)
    assert primeiro["id"] == segundo["id"]
    assert len(fila.listar(criado["id"])) == 1
    assert primeiro["priority"] == 7


def test_claim_respeita_prioridade(fila: QueueEngine, projetos: ProjectManager):
    baixa = projetos.criar("Baixa", "repo", "a")
    alta = projetos.criar("Alta", "repo", "a")
    fila.enfileirar(baixa["id"], 1, priority=1)
    fila.enfileirar(alta["id"], 2, priority=9)
    escolhido = fila.claim("worker-1")
    assert escolhido["project_id"] == alta["id"]
    assert escolhido["priority"] == 9
    assert escolhido["status"] == "running"
    assert escolhido["worker"] == "worker-1"
    assert escolhido["attempts"] == 1
    assert escolhido["lease_until"]


def test_claim_respeita_um_job_ativo_por_workspace(fila: QueueEngine,
                                                    projetos: ProjectManager):
    criado = projetos.criar("Demo", "repo", "a")
    fila.enfileirar(criado["id"], 1)
    fila.enfileirar(criado["id"], 2)
    primeiro = fila.claim("worker-1")
    assert primeiro["phase"] == 1
    assert fila.claim("worker-2") is None
    assert fila.concluir(primeiro["id"]) is True
    segundo = fila.claim("worker-2")
    assert segundo["phase"] == 2


def test_claim_filtra_por_fase(fila: QueueEngine, projetos: ProjectManager):
    criado = projetos.criar("Demo", "repo", "a")
    fila.enfileirar(criado["id"], 1)
    fila.enfileirar(criado["id"], 2)
    escolhido = fila.claim("worker", phases=[2])
    assert escolhido["phase"] == 2


def test_claim_valida_worker(fila: QueueEngine):
    with pytest.raises(ValueError):
        fila.claim("")
    with pytest.raises(ValueError):
        fila.claim(None)  # type: ignore[arg-type]


def test_heartbeat_renova_lease_e_valida_worker(fila: QueueEngine, projetos: ProjectManager,
                                                 monkeypatch):
    relogio = _relogio(monkeypatch)
    criado = projetos.criar("Demo", "repo", "a")
    job = fila.enfileirar(criado["id"], 1)
    claim = fila.claim("worker-1")
    lease_inicial = claim["lease_until"]
    assert fila.heartbeat(job["id"], "outro-worker") is False
    relogio.avancar(30)
    assert fila.heartbeat(job["id"], "worker-1") is True
    assert fila.obter(job["id"])["lease_until"] > lease_inicial
    assert fila.heartbeat("inexistente", "worker-1") is False


def test_expiracao_de_lease_recupera_job(fila: QueueEngine, projetos: ProjectManager,
                                          monkeypatch):
    relogio = _relogio(monkeypatch)
    criado = projetos.criar("Demo", "repo", "a")
    job = fila.enfileirar(criado["id"], 1)
    fila.claim("worker-1")
    relogio.avancar(301)
    assert fila.heartbeat(job["id"], "worker-1") is False
    assert fila.recuperar_expirados() == 1
    recuperado = fila.obter(job["id"])
    assert recuperado["status"] == "pending"
    assert recuperado["worker"] is None
    assert recuperado["lease_until"] is None
    assert fila.recuperar_expirados() == 0
    assert fila.claim("worker-2")["id"] == job["id"]


def test_concluir_job_limpa_lease_e_e_terminal(fila: QueueEngine, projetos: ProjectManager):
    criado = projetos.criar("Demo", "repo", "a")
    job = fila.enfileirar(criado["id"], 1)
    fila.claim("worker-1")
    assert fila.concluir(job["id"]) is True
    concluido = fila.obter(job["id"])
    assert concluido["status"] == "concluido"
    assert concluido["lease_until"] is None
    assert fila.concluir(job["id"]) is False
    assert fila.claim("worker-2") is None


def test_falhar_registra_motivo_redactado(fila: QueueEngine, projetos: ProjectManager,
                                           db: Database):
    criado = projetos.criar("Demo", "repo", "a")
    job = fila.enfileirar(criado["id"], 1)
    fila.claim("worker-1")
    segredo = "ghp_" + "b" * 30
    assert fila.falhar(job["id"], f"erro: {segredo}") is True
    assert fila.obter(job["id"])["status"] == "falhou"
    detalhes = db.query("SELECT detalhes FROM job_steps WHERE job_id = ?", (job["id"],))
    assert detalhes and segredo not in detalhes[0]["detalhes"]


def test_cancelar_preserva_estado_do_job(fila: QueueEngine, projetos: ProjectManager):
    criado = projetos.criar("Demo", "repo", "a")
    job = fila.enfileirar(criado["id"], 1)
    fila.claim("worker-1")
    assert fila.cancelar(job["id"]) is True
    cancelado = fila.obter(job["id"])
    assert cancelado["status"] == "cancelado"
    assert cancelado["worker"] == "worker-1"
    assert cancelado["attempts"] == 1
    assert fila.claim("worker-2") is None


def test_pausa_cooperativa_e_recuperada_por_expiracao(fila: QueueEngine,
                                                       projetos: ProjectManager,
                                                       monkeypatch):
    relogio = _relogio(monkeypatch)
    criado = projetos.criar("Demo", "repo", "a")
    job = fila.enfileirar(criado["id"], 1)
    fila.claim("worker-1")
    assert fila.solicitar_pausa(job["id"]) is True
    assert fila.obter(job["id"])["status"] == "paused"
    assert fila.claim("worker-2") is None
    relogio.avancar(301)
    assert fila.recuperar_expirados() == 1
    assert fila.obter(job["id"])["status"] == "pending"
    assert fila.claim("worker-2")["id"] == job["id"]


def test_listar_por_projeto(fila: QueueEngine, projetos: ProjectManager):
    primeiro = projetos.criar("Um", "repo", "a")
    segundo = projetos.criar("Dois", "repo", "a")
    j1 = fila.enfileirar(primeiro["id"], 1)
    j2 = fila.enfileirar(segundo["id"], 1)
    assert [j["id"] for j in fila.listar(primeiro["id"])] == [j1["id"]]
    assert [j["id"] for j in fila.listar(segundo["id"])] == [j2["id"]]
    assert {j["id"] for j in fila.listar()} == {j1["id"], j2["id"]}


def test_corrrida_de_workers_apenas_um_ganha(fila: QueueEngine, projetos: ProjectManager):
    criado = projetos.criar("Demo", "repo", "a")
    fila.enfileirar(criado["id"], 1)
    barreira = threading.Barrier(2)

    def tentar(worker: str):
        barreira.wait()
        return fila.claim(worker)

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(tentar, ["w1", "w2"]))
    assert sum(r is not None for r in resultados) == 1
    assert len(fila.listar()) == 1
    assert fila.obter(fila.listar()[0]["id"])["status"] == "running"
