# -*- coding: utf-8 -*-
"""Testes da unidade D: validação, monitoramento, deploy e recuperação.

Escritos antes da implementação (TDD). Nenhum teste altera a NIA pai.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import stat
import time
from types import SimpleNamespace
import zipfile

import pytest

from app.config import Settings
from services.database import Database


# --------------------------------------------------------------------------
# Fixtures e auxiliares
# --------------------------------------------------------------------------

MANIFESTO_VALIDO = {
    "api": 1,
    "versao": "1.0.0",
    "id": "plugin_teste",
    "nome": "Plugin Teste",
    "licenca": "MIT",
    "adaptador": "adaptador.py",
}
UPSTREAM_VALIDO = {
    "origem": "local",
    "repositorio": "https://github.com/org/repo.git",
    "revisao": "abc123",
}
ARQUIVOS_VALIDOS = {"adaptador.py": b"def executar():\n    return 1\n", "dados.txt": b"payload"}


def _zip_pacote(destino: Path, *, manifest=None, upstream=None, arquivos=None,
                hashes=None, attrs=None) -> Path:
    """Cria um .niateck de teste sem extrair/executar nada."""
    manifest = dict(MANIFESTO_VALIDO if manifest is None else manifest)
    upstream = dict(UPSTREAM_VALIDO if upstream is None else upstream)
    arquivos = dict(ARQUIVOS_VALIDOS if arquivos is None else arquivos)
    manifest["hashes"] = (
        {nome: hashlib.sha256(dados).hexdigest() for nome, dados in arquivos.items()}
        if hashes is None else dict(hashes)
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
        zf.writestr("upstream.json", json.dumps(upstream, ensure_ascii=False))
        for nome, dados in arquivos.items():
            info = zipfile.ZipInfo(nome)
            if attrs and nome in attrs:
                info.external_attr = attrs[nome]
            zf.writestr(info, dados)
    return destino


def _iso(instante: datetime) -> str:
    return instante.isoformat(timespec="seconds").replace("+00:00", "Z")


@pytest.fixture
def ctx(tmp_root):
    settings = Settings(tmp_root)
    settings.preparar_diretorios()
    db = Database(settings.database_path)
    db.migrate()
    return settings, db


@pytest.fixture
def build_valida(ctx):
    settings, db = ctx
    pacote = _zip_pacote(settings.builds_dir / "build_teste.niateck")
    digest = hashlib.sha256(pacote.read_bytes()).hexdigest()
    db.insert("builds", {
        "id": "build_teste", "plugin_id": "plugin_teste", "version": "1.0.0",
        "sha256": digest, "status": "pending", "tamanho": pacote.stat().st_size,
    })
    return pacote


# --------------------------------------------------------------------------
# services.validation — ValidadorPacote
# --------------------------------------------------------------------------

def test_validador_aceita_pacote_valido(tmp_root):
    from services.validation import ValidadorPacote

    pacote = _zip_pacote(tmp_root / "valido.niateck")
    rel = ValidadorPacote().validar(pacote)
    assert rel.ok is True
    assert rel.motivos == ()
    assert rel.manifest["id"] == "plugin_teste"
    assert rel.upstream["revisao"] == "abc123"
    assert "manifest.json" in rel.entradas and "adaptador.py" in rel.entradas


def test_validador_rejeita_travessia(tmp_root):
    from services.validation import ValidadorPacote

    pacote = _zip_pacote(tmp_root / "travessia.niateck",
                         arquivos={"../segredo.txt": b"vazamento"})
    rel = ValidadorPacote().validar(pacote)
    assert rel.ok is False
    assert any("travessia" in m for m in rel.motivos)


def test_validador_rejeita_zip_bomb_por_expansao(tmp_root):
    from services.validation import ValidadorPacote

    pacote = _zip_pacote(tmp_root / "bomba.niateck",
                         arquivos={"grande.bin": b"A" * 2000},
                         hashes={"grande.bin": hashlib.sha256(b"A" * 2000).hexdigest()})
    manifest = json.loads(zipfile.ZipFile(pacote).read("manifest.json"))
    manifest["adaptador"] = "grande.bin"
    with zipfile.ZipFile(pacote, "w") as zf:
        zf.writestr("manifest.json", json.dumps(manifest))
        zf.writestr("upstream.json", json.dumps(UPSTREAM_VALIDO))
        zf.writestr("grande.bin", b"A" * 2000)
    rel = ValidadorPacote(limite_expansao=64).validar(pacote)
    assert rel.ok is False
    assert any("expansão" in m for m in rel.motivos)


def test_validador_rejeita_colisao_de_caminhos(tmp_root):
    from services.validation import ValidadorPacote

    arquivos = {"adaptador.py": b"a", "Adaptador.py": b"b"}
    pacote = _zip_pacote(tmp_root / "colisao.niateck", arquivos=arquivos)
    rel = ValidadorPacote().validar(pacote)
    assert rel.ok is False
    assert any("colisão" in m for m in rel.motivos)


def test_validador_rejeita_hash_divergente(tmp_root):
    from services.validation import ValidadorPacote

    pacote = _zip_pacote(tmp_root / "hash.niateck", hashes={"adaptador.py": "0" * 64})
    rel = ValidadorPacote().validar(pacote)
    assert rel.ok is False
    assert any("Hash não confere" in m for m in rel.motivos)


def test_validador_rejeita_assinatura_pendente(tmp_root):
    from services.validation import ValidadorPacote

    manifest = dict(MANIFESTO_VALIDO, assinatura="assinatura-sin-verificador")
    pacote = _zip_pacote(tmp_root / "assinado.niateck", manifest=manifest)
    rel = ValidadorPacote().validar(pacote)
    assert rel.ok is False
    assert any("Assinatura presente" in m for m in rel.motivos)


def test_validador_rejeita_credencial_em_url(tmp_root):
    from services.validation import ValidadorPacote

    upstream = dict(UPSTREAM_VALIDO, origem="https://user:pass@example.com/repo.git")
    pacote = _zip_pacote(tmp_root / "credencial.niateck", upstream=upstream)
    rel = ValidadorPacote().validar(pacote)
    assert rel.ok is False
    assert any("credencial" in m for m in rel.motivos)


def test_validador_rejeita_symlink_e_nome_reservado(tmp_root):
    from services.validation import ValidadorPacote

    attrs = {"adaptador.py": (stat.S_IFLNK | 0o777) << 16}
    pacote = _zip_pacote(tmp_root / "symlink.niateck", attrs=attrs)
    rel = ValidadorPacote().validar(pacote)
    assert any("symlink" in m for m in rel.motivos)

    pacote = _zip_pacote(tmp_root / "reservado.niateck",
                         arquivos={**ARQUIVOS_VALIDOS, "CON.txt": b"x"})
    rel = ValidadorPacote().validar(pacote)
    assert any("reservado" in m for m in rel.motivos)


def test_validador_rejeita_api_id_e_limites(tmp_root):
    from services.validation import ValidadorPacote

    manifest = dict(MANIFESTO_VALIDO, api=2, id="1invalido")
    pacote = _zip_pacote(tmp_root / "ruim.niateck", manifest=manifest)
    rel = ValidadorPacote().validar(pacote)
    assert any("API do manifesto" in m for m in rel.motivos)
    assert any("Identificador" in m for m in rel.motivos)

    pacote = _zip_pacote(tmp_root / "muitos.niateck")
    rel = ValidadorPacote(limite_arquivos=2).validar(pacote)
    assert any("quantidade de entradas" in m for m in rel.motivos)

    (tmp_root / "corrompido.niateck").write_bytes(b"nao eh zip")
    rel = ValidadorPacote().validar(tmp_root / "corrompido.niateck")
    assert any("ZIP inválido" in m for m in rel.motivos)


def test_validador_e_somente_leitura(tmp_root):
    from services.validation import ValidadorPacote

    pacote = _zip_pacote(tmp_root / "somente_leitura.niateck")
    antes = sorted(p.name for p in tmp_root.iterdir())
    ValidadorPacote().validar(pacote)
    assert sorted(p.name for p in tmp_root.iterdir()) == antes


# --------------------------------------------------------------------------
# services.monitoring — Monitor
# --------------------------------------------------------------------------

class FakeWatcher:
    def __init__(self, callback):
        self.callback = callback
        self.caminhos = []
        self.parado = False

    def add(self, caminho):
        self.caminhos.append(str(caminho))

    def remove(self, caminho):
        self.caminhos.remove(str(caminho))

    def stop(self):
        self.parado = True

    def disparar(self, caminho):
        self.callback(str(caminho))


class FakeTimer:
    def __init__(self, atraso, func, args=()):
        self.atraso = atraso
        self.func = func
        self.args = args
        self.cancelado = False
        self.iniciado = False

    def start(self):
        self.iniciado = True
        return self

    def cancel(self):
        self.cancelado = True

    def disparar(self):
        if not self.cancelado:
            self.func(*self.args)


def _monitor_fake(ctx):
    from services import monitoring
    from services.monitoring import Monitor

    settings, db = ctx
    watchers, timers = [], []

    def timer_factory(atraso, func, args=()):
        timer = FakeTimer(atraso, func, args)
        timers.append(timer)
        return timer

    def criar_watcher(cb):
        watcher = FakeWatcher(cb)
        watchers.append(watcher)
        return watcher

    monitor = Monitor(db, settings, criar_watcher, timer_factory=timer_factory)
    return monitor, watchers, timers, monitoring


def test_monitor_debounce_agrupa_disparos(ctx):
    monitor, watchers, timers, _ = _monitor_fake(ctx)
    caminho = ctx[0].builds_dir / "arquivo.txt"
    chamadas = []
    monitor.debounce(0.5)
    monitor.registrar(caminho, lambda p: chamadas.append(p))
    watcher = watchers[0]

    watcher.disparar(caminho)
    watcher.disparar(caminho)
    assert len(timers) == 2
    assert timers[0].cancelado is True
    assert timers[1].atraso == 0.5
    timers[1].disparar()
    assert chamadas == [str(caminho)]


def test_monitor_debounce_padrao_e_settings(ctx):
    monitor, watchers, timers, _ = _monitor_fake(ctx)
    assert monitor.debounce() == 0.8
    caminho = ctx[0].builds_dir / "outro.txt"
    monitor.registrar(caminho, lambda p: None)
    watchers[0].disparar(caminho)
    assert timers[0].atraso == ctx[0].watcher_debounce
    with pytest.raises(ValueError):
        monitor.debounce(-1)


def test_monitor_parar_cancela_timers_e_watcher(ctx):
    monitor, watchers, timers, _ = _monitor_fake(ctx)
    caminho = ctx[0].builds_dir / "parar.txt"
    chamadas = []
    monitor.debounce(0.2)
    monitor.registrar(caminho, lambda p: chamadas.append(p))
    watcher = watchers[0]
    watcher.disparar(caminho)
    timer = timers[0]

    monitor.parar()
    assert timer.cancelado is True
    assert watcher.parado is True
    watcher.disparar(caminho)
    timer.disparar()
    assert chamadas == []
    with pytest.raises(RuntimeError):
        monitor.registrar(caminho, lambda p: None)


def test_monitor_metricas_reais_sem_invencao(ctx, monkeypatch):
    monitor, _, _, modulo = _monitor_fake(ctx)

    class FakeModulo:
        @staticmethod
        def cpu_percent(interval=None):
            return 12.5

        class Process:
            @staticmethod
            def memory_info():
                return SimpleNamespace(rss=2048)

            @staticmethod
            def cpu_percent(interval=None):
                return 3.0

    monkeypatch.setattr(modulo, "_obter_psutil", lambda: FakeModulo())
    metricas = monitor.coletar_metricas()
    assert metricas["cpu_percent"] == 12.5
    assert metricas["ram_bytes"] == 2048
    assert metricas["origem"] == "psutil"
    assert metricas["motivo"] is None

    monkeypatch.setattr(modulo, "_obter_psutil", lambda: None)
    sem_psutil = monitor.coletar_metricas()
    assert sem_psutil["cpu_percent"] is None
    assert sem_psutil["ram_bytes"] is None
    assert sem_psutil["origem"] is None
    assert "psutil" in sem_psutil["motivo"]


def test_monitor_logs_rotativos(ctx):
    monitor, _, _, _ = _monitor_fake(ctx)
    logs = ctx[0].logs_dir
    (logs / "factory.log").write_bytes(b"x" * 2048)

    destino = monitor.logs_rotativos(max_bytes=1024, backups=2)
    assert destino.is_file()
    assert (logs / "factory.1.log").exists()
    linhas = destino.read_text(encoding="utf-8").strip().splitlines()
    assert len(linhas) == 1
    registro = json.loads(linhas[0])
    assert "cpu_percent" in registro and "motivo" in registro


# --------------------------------------------------------------------------
# services.deployment — Deployment
# --------------------------------------------------------------------------

class FakeNia:
    """Adaptador somente leitura: qualquer método de escrita falha no teste."""

    def __init__(self, raiz):
        self.raiz = Path(raiz)
        self.leituras = []

    def disponivel(self):
        self.leituras.append("disponivel")
        return True

    def fingerprint(self):
        self.leituras.append("fingerprint")
        return {"contrato": "fake"}

    def caminho_instalacao(self):
        self.leituras.append("caminho_instalacao")
        return self.raiz

    def __getattr__(self, nome):
        raise AssertionError("acesso de escrita na NIA não permitido: " + nome)


class FakeRunner:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr
        self.chamadas = []

    def run(self, argv, cwd=None, timeout=60):
        self.chamadas.append((argv, cwd, timeout))
        return SimpleNamespace(returncode=self.returncode,
                               stdout=self.stdout, stderr=self.stderr)


def test_preparar_cria_backup_e_staging_apos_validar(ctx, build_valida):
    from services.deployment import Deployment

    settings, db = ctx
    resultado = Deployment(db, settings).preparar("build_teste")
    registro = db.get("deployments", resultado["id"])
    assert resultado["estado"] == "preparado"
    assert registro["estado"] == "preparado"
    assert Path(registro["backup"]).is_file()
    assert Database(registro["backup"]).get("builds", "build_teste") is not None
    assert (Path(resultado["staging"]) / "pacote.niateck").is_file()


def test_preparar_recusa_pacote_invalido_sem_backup(ctx):
    from services.deployment import Deployment

    settings, db = ctx
    pacote = _zip_pacote(settings.builds_dir / "invalida.niateck",
                         manifest=dict(MANIFESTO_VALIDO, api=2))
    digest = hashlib.sha256(pacote.read_bytes()).hexdigest()
    db.insert("builds", {"id": "invalida", "plugin_id": "plugin_teste",
                         "version": "1.0.0", "sha256": digest, "status": "pending"})

    with pytest.raises(ValueError, match="Pacote recusado"):
        Deployment(db, settings).preparar("invalida")
    assert db.query("SELECT COUNT(*) AS n FROM deployments")[0]["n"] == 0
    assert list(settings.backups_dir.glob("*.sqlite")) == []


def test_instalar_experimental_valida_smoke_e_respeita_nia(ctx, build_valida):
    from services.deployment import Deployment

    settings, db = ctx
    nia_fake = FakeNia(settings.root.parent / "nia_falsa")
    nia_fake.raiz.mkdir(parents=True, exist_ok=True)
    dep = Deployment(db, settings, nia=nia_fake)
    preparado = dep.preparar("build_teste")
    resultado = dep.instalar_experimental(preparado["id"])

    assert resultado["estado"] == "experimental"
    assert resultado["ok"] is True
    assert resultado["motivos"] == []
    assert db.get("deployments", preparado["id"])["estado"] == "experimental"
    destino = Path(resultado["destino"])
    assert destino.is_relative_to(settings.builds_dir.resolve())
    assert (destino / "pacote.niateck").is_file()
    assert list(nia_fake.raiz.iterdir()) == []


def test_plugin_manager_com_deployment_real_nao_faz_rollback(ctx, build_valida):
    from core.plugin_manager import PluginManager
    from services.deployment import Deployment

    settings, db = ctx
    nia_fake = FakeNia(settings.root.parent / "nia_falsa")
    nia_fake.raiz.mkdir(parents=True, exist_ok=True)
    dep = Deployment(db, settings, nia=nia_fake)
    manager = PluginManager(db, settings, nia_fake, dep)

    antes = len(db.query("SELECT id FROM jobs"))
    resultado = manager.instalar_experimental("build_teste")
    assert resultado["sucesso"] is True
    assert db.get("builds", "build_teste")["status"] == "instalado"
    assert len(db.query("SELECT id FROM jobs")) == antes
    assert nia_fake.raiz.exists()


def test_smoke_test_falha_com_hash_e_faz_rollback(ctx, build_valida):
    from services.deployment import Deployment

    settings, db = ctx
    dep = Deployment(db, settings)
    preparado = dep.preparar("build_teste")
    db.update("builds", "build_teste", {"sha256": "0" * 64})

    smoke = dep.smoke_test(preparado["id"])
    assert smoke["ok"] is False
    assert any("Hash da build" in m for m in smoke["motivos"])

    with pytest.raises(RuntimeError, match="Smoke test falhou"):
        dep.instalar_experimental(preparado["id"])
    assert db.get("deployments", preparado["id"])["estado"] == "revertido"


def test_rollback_restaura_banco_e_arquivos(ctx, build_valida):
    from services.deployment import Deployment

    settings, db = ctx
    dep = Deployment(db, settings)
    preparado = dep.preparar("build_teste")
    dep.instalar_experimental(preparado["id"])
    destino = Path(db.get("deployments", preparado["id"])["destino"])

    db.insert("projects", {"id": "p_sentinela", "name": "Temporario",
                           "repository": "local", "revision": "abc", "status": "pending"})
    assert db.get("projects", "p_sentinela") is not None
    assert destino.exists()

    assert dep.rollback(preparado["id"]) is True
    assert db.get("projects", "p_sentinela") is None
    assert not destino.exists()
    assert db.get("deployments", preparado["id"])["estado"] == "revertido"


def test_producao_e_publicacao_exigem_aprovacao_humana(ctx):
    from services.deployment import Deployment

    settings, db = ctx
    dep = Deployment(db, settings)
    assert dep.exigir_aprovacao("experimental") is True
    assert dep.exigir_aprovacao("producao") is False
    assert dep.exigir_aprovacao("publicacao") is False
    assert dep.exigir_aprovacao("PUBLISH") is False
    with pytest.raises(ValueError):
        dep.registrar_aprovacao("producao", "")

    assert dep.registrar_aprovacao("producao", "humano aprovou") is True
    assert dep.exigir_aprovacao("producao") is True
    assert dep.exigir_aprovacao("publicacao") is False


def test_smoke_test_com_runner_redata_saida(ctx, build_valida):
    from services.deployment import Deployment

    settings, db = ctx
    settings.smoke_argv = ["eco", "ok"]
    runner = FakeRunner(stdout="token=SUPERSECRETO123\n")
    dep = Deployment(db, settings, runner=runner)
    preparado = dep.preparar("build_teste")

    resultado = dep.smoke_test(preparado["id"])
    assert resultado["ok"] is True
    assert resultado["argv"][0] == "eco"
    assert isinstance(resultado["argv"], tuple)
    assert "SUPERSECRETO123" not in resultado["saida"]
    assert "[REDACTED]" in resultado["saida"]


# --------------------------------------------------------------------------
# services.recovery — Recovery
# --------------------------------------------------------------------------

def test_verificar_integridade_aceita_esquema_v1_e_v2(ctx):
    from services.recovery import Recovery

    settings, db = ctx
    db.execute("PRAGMA user_version = 1")
    assert Recovery(db, settings).verificar_integridade()["ok"] is True
    db.execute("PRAGMA user_version = 2")
    assert Recovery(db, settings).verificar_integridade()["ok"] is True
    db.execute("PRAGMA user_version = 99")
    assert Recovery(db, settings).verificar_integridade()["ok"] is False


def test_verificar_integridade_detecta_banco_sao_e_corrompido(ctx, tmp_root):
    from services.recovery import Recovery

    settings, db = ctx
    sao = Recovery(db, settings).verificar_integridade()
    assert sao["ok"] is True
    assert sao["user_version"] == 2
    assert sao["problemas"] == []

    quebrado = tmp_root / "quebrado.sqlite"
    quebrado.write_bytes(b"isso nao eh sqlite")
    db2 = Database(quebrado)
    rel = Recovery(db2, settings).verificar_integridade()
    assert rel["ok"] is False
    assert rel["problemas"]


def test_recuperar_locks_apenas_orfaos(ctx):
    from services.recovery import Recovery

    settings, db = ctx
    estado = settings.root / "state"
    estado.mkdir(parents=True, exist_ok=True)
    orfao = estado / "orfao.lock"
    orfao.write_text(json.dumps({"pid": 999999, "criado": time.time() - 10000}),
                     encoding="utf-8")
    vivo = estado / "vivo.lock"
    rec = Recovery(db, settings, processo_vivo=lambda pid: pid == os.getpid())
    vivo.write_text(json.dumps({"pid": os.getpid(), "criado": time.time(),
                                "identidade": rec._identidade_atual()}), encoding="utf-8")

    assert rec.recuperar_locks() == 1
    assert not orfao.exists()
    assert vivo.exists()


def test_reconciliar_pid_reutilizado_e_morto(ctx):
    from services.recovery import Recovery

    settings, db = ctx
    agora = datetime.now(timezone.utc)
    for identificador, pid, inicio in (
        ("s_morto", 999999, agora),
        ("s_reutilizado", os.getpid(), datetime(2000, 1, 1, tzinfo=timezone.utc)),
        ("s_vivo", os.getpid(), agora),
    ):
        db.insert("sessions", {"id": identificador, "pid": pid, "state": "iniciada",
                               "started_at": _iso(inicio), "updated_at": _iso(agora)})

    rec = Recovery(db, settings,
                   processo_vivo=lambda pid: pid == os.getpid(),
                   inicio_processo=lambda pid: time.time())
    assert rec.reconciliar_pid() == 2
    assert db.get("sessions", "s_morto")["state"] == "encerrada"
    assert db.get("sessions", "s_reutilizado")["state"] == "encerrada"
    assert db.get("sessions", "s_vivo")["state"] == "iniciada"


def test_reconstruir_indice_eventos_e_idempotente(ctx):
    from services.recovery import Recovery

    settings, db = ctx
    eventos = [
        {"event_id": "e1", "type": "unit.started", "payload": {"fase": 1}},
        {"event_id": "e2", "type": "unit.done", "payload": {"fase": 1}},
        {"event_id": "e1", "type": "duplicado", "payload": {"fase": 9}},
        "linha invalida",
    ]
    (settings.data_dir / "events.jsonl").write_text(
        "\n".join(x if isinstance(x, str) else json.dumps(x) for x in eventos),
        encoding="utf-8")

    rec = Recovery(db, settings)
    assert rec.reconstruir_indice_eventos() == 2
    assert rec.reconstruir_indice_eventos() == 0
    assert db.query("SELECT COUNT(*) AS n FROM events")[0]["n"] == 2


def test_relatorio_nao_altera_estado(ctx):
    from services.recovery import Recovery

    settings, db = ctx
    (settings.data_dir / "events.jsonl").write_text(
        json.dumps({"event_id": "e1", "type": "unit.started"}), encoding="utf-8")
    relatorio = Recovery(db, settings).relatorio()
    assert relatorio["integridade"]["ok"] is True
    assert relatorio["eventos"] == 0
    assert relatorio["locks_orfos"] == 0
    assert relatorio["sessoes_obsoletas"] == 0
    assert db.query("SELECT COUNT(*) AS n FROM events")[0]["n"] == 0
