# -*- coding: utf-8 -*-
"""Deploy controlado de builds .niateck na Factory.

Nunca altera a NIA pai: a instalação experimental é isolada dentro da própria
Factory. Preparação exige validação prévia e backup do banco; instalação só
prossegue após smoke test satisfatório, com rollback de arquivos e dados.
Produção/publicação permanecem bloqueadas até aprovação humana explícita.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time
import uuid

from core.security import SecurityError, build_argv, ensure_within, redact
from services.checkpoints import atomic_write_json
from services.validation import ValidadorPacote

__all__ = ["Deployment"]

# Operações sensíveis: exigem evidência de aprovação humana registrada.
_BLOQUEADAS = frozenset({
    "producao", "producao_produtiva", "production", "publish", "publicacao",
    "release", "deploy_producao", "publicar",
})


def _normalizar(operacao: str) -> str:
    return str(operacao).strip().lower().replace("-", "_").replace(" ", "_")


def _sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


class Deployment:
    """Prepara, instala experimentalmente e reverte deployments."""

    def __init__(self, db, settings, nia=None, runner=None, *, validador=None,
                 aprovacoes=None):
        self.db = db
        self.settings = settings
        self.nia = nia
        self.runner = runner
        self.validador = validador or ValidadorPacote()
        self._aprovacoes = set(aprovacoes or ())

    # ---------- auxiliares ----------

    def _metadados(self, deploy_id: str) -> dict:
        caminho = Path(self.settings.backups_dir) / f"{deploy_id}.json"
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
            return dados if isinstance(dados, dict) else {}
        except (OSError, ValueError):
            return {}

    def _salvar_metadados(self, deploy_id: str, dados: dict) -> None:
        atomic_write_json(Path(self.settings.backups_dir) / f"{deploy_id}.json", dados)

    def _pacote_da_build(self, build: dict) -> Path:
        """Localiza o pacote somente dentro de builds_dir."""
        raiz = Path(self.settings.builds_dir)
        candidatos = [build.get("caminho")]
        candidatos.append(raiz / f"{build['id']}.niateck")
        candidatos.append(raiz / build["id"] / "pacote.niateck")
        for candidato in candidatos:
            if not candidato:
                continue
            try:
                alvo = ensure_within(raiz, candidato)
            except (SecurityError, ValueError):
                continue
            if alvo.is_file():
                return alvo
        raise FileNotFoundError("Pacote da build não encontrado: " + str(build["id"]))

    def _staging(self, deploy_id: str) -> Path:
        return ensure_within(Path(self.settings.builds_dir),
                             Path(self.settings.builds_dir) / "staging" / deploy_id)

    def _verificar_nia(self) -> None:
        """Somente leitura do adaptador: nunca escreve na NIA pai."""
        if self.nia is None:
            return
        disponivel = getattr(self.nia, "disponivel", None)
        if callable(disponivel) and not disponivel():
            raise RuntimeError("NIA indisponível para instalação experimental")
        fingerprint = getattr(self.nia, "fingerprint", None)
        if callable(fingerprint):
            fingerprint()

    # ---------- preparação ----------

    def preparar(self, build_id: str) -> dict:
        """Valida o pacote, faz backup do banco e copia para staging."""
        build = self.db.get("builds", build_id)
        if build is None:
            raise ValueError("Build não encontrada: " + str(build_id))
        pacote = self._pacote_da_build(build)

        relatorio = self.validador.validar(pacote)
        if not relatorio.ok:
            raise ValueError("Pacote recusado: " + "; ".join(relatorio.motivos))
        digest = _sha256(pacote)
        if build.get("sha256") and digest != build["sha256"]:
            raise ValueError("Hash da build não confere: " + str(build_id))

        destino_backup = Path(self.settings.backups_dir) / (
            f"{build_id}-{time.time_ns()}.sqlite")
        backup = self.db.backup(destino_backup)
        staging = self._staging(build_id)
        if staging.exists():
            shutil.rmtree(staging)
        staging.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pacote, staging / "pacote.niateck")

        deploy_id = "dep_" + uuid.uuid4().hex[:12]
        self.db.insert("deployments", {
            "id": deploy_id,
            "build_id": build_id,
            "destino": str(staging),
            "estado": "preparado",
            "backup": str(backup),
        })
        self._salvar_metadados(deploy_id, {
            "db": str(backup), "staging": str(staging),
            "destino": None, "destino_anterior": None,
        })
        return {
            "id": deploy_id,
            "build_id": build_id,
            "estado": "preparado",
            "backup": str(backup),
            "staging": str(staging),
            "pacote": str(pacote),
            "hash": digest,
            "validacao": {"ok": bool(relatorio.ok), "motivos": list(relatorio.motivos)},
        }

    # ---------- smoke test ----------

    def smoke_test(self, deploy_id: str) -> dict:
        """Reinspeciona o pacote, confere hash e executa argv opcional injetado."""
        deploy = self.db.get("deployments", deploy_id)
        if deploy is None:
            raise ValueError("Deployment não encontrado: " + str(deploy_id))
        build = self.db.get("builds", deploy["build_id"])
        if build is None:
            raise ValueError("Build do deployment não encontrada")

        motivos: list[str] = []
        pacote = ensure_within(Path(self.settings.builds_dir),
                               Path(deploy["destino"]) / "pacote.niateck")
        if not pacote.is_file():
            return {"ok": False, "motivos": ["Pacote em staging ausente."],
                    "hash": None, "argv": None, "codigo": None, "saida": "",
                    "manifest": {}}
        relatorio = self.validador.validar(pacote)
        if not relatorio.ok:
            motivos.extend(relatorio.motivos)
        digest = _sha256(pacote)
        if build.get("sha256") and digest != build["sha256"]:
            motivos.append("Hash da build não confere: " + str(build["id"]))

        argv = None
        codigo = None
        saida = ""
        configurado = getattr(self.settings, "smoke_argv", None)
        if configurado and self.runner is not None:
            try:
                argv = build_argv(str(configurado[0]), list(configurado[1:]),
                                  cwd=pacote.parent)
                resultado = self.runner.run(argv, cwd=str(pacote.parent), timeout=60)
                codigo = int(getattr(resultado, "returncode", -1))
                bruto = (getattr(resultado, "stdout", "") or "") + "\n" + (
                    getattr(resultado, "stderr", "") or "")
                saida = redact(bruto)
                if codigo != 0:
                    motivos.append(f"Smoke test retornou {codigo}")
            except Exception as exc:
                motivos.append("Falha ao executar smoke test: " + type(exc).__name__)
        return {
            "ok": not bool(motivos),
            "motivos": tuple(motivos),
            "hash": digest,
            "argv": argv,
            "codigo": codigo,
            "saida": saida,
            "manifest": relatorio.manifest,
        }

    # ---------- instalação experimental ----------

    def instalar_experimental(self, deploy_id: str) -> dict:
        """Só instala após validação + smoke test; falha reverte tudo."""
        deploy = self.db.get("deployments", deploy_id)
        if deploy is None:
            raise ValueError("Deployment não encontrado: " + str(deploy_id))
        if deploy["estado"] != "preparado":
            raise ValueError("Deployment não está preparado: " + str(deploy_id))

        self._verificar_nia()
        smoke = self.smoke_test(deploy_id)
        if not smoke["ok"]:
            self.rollback(deploy_id)
            raise RuntimeError("Smoke test falhou: " + "; ".join(smoke["motivos"]))

        identificador = smoke["manifest"]["id"]
        versao = smoke["manifest"].get("versao", "")
        raiz = Path(self.settings.builds_dir)
        destino = ensure_within(raiz, raiz / "experimental" / identificador)
        meta = self._metadados(deploy_id)
        anterior = meta.get("destino_anterior")

        if destino.exists():
            if anterior and Path(anterior).exists():
                shutil.rmtree(anterior)
            else:
                anterior = str(Path(self.settings.backups_dir) /
                               f"{deploy_id}-anterior")
                if Path(anterior).exists():
                    shutil.rmtree(anterior)
            shutil.move(str(destino), str(anterior))
        destino.mkdir(parents=True, exist_ok=True)
        pacote_staging = Path(meta.get("staging") or deploy["destino"]) / "pacote.niateck"
        shutil.copy2(pacote_staging, destino / "pacote.niateck")
        atomic_write_json(destino / "manifesto.json", {
            "id": identificador, "versao": versao, "deploy_id": deploy_id,
            "hash": smoke["hash"], "estado": "experimental",
        })
        self.db.update("deployments", deploy_id, {
            "estado": "experimental", "destino": str(destino),
        })
        meta.update({"destino": str(destino), "destino_anterior": anterior})
        self._salvar_metadados(deploy_id, meta)
        self.db.insert("audit_log", {
            "acao": "install_experimental", "alvo": deploy_id,
            "detalhes": redact(f"{identificador} {versao} {smoke['hash']}"),
        })
        return {"ok": True, "motivos": [], "id": deploy_id, "estado": "experimental",
                "plugin_id": identificador, "versao": versao, "destino": str(destino),
                "smoke": smoke}

    # ---------- rollback ----------

    def rollback(self, deploy_id: str) -> bool:
        """Restaura o banco do backup e o diretório de destino anterior."""
        deploy = self.db.get("deployments", deploy_id)
        if deploy is None:
            return False
        meta = self._metadados(deploy_id)
        caminho_banco = meta.get("db") or deploy.get("backup")
        if not caminho_banco or not Path(caminho_banco).is_file():
            return False

        destino = meta.get("destino")
        anterior = meta.get("destino_anterior")
        try:
            with sqlite3.connect(str(caminho_banco)) as origem:
                origem.backup(self.db.connection)
        except sqlite3.Error:
            return False

        if destino:
            try:
                alvo = ensure_within(Path(self.settings.builds_dir), destino)
            except (SecurityError, ValueError):
                alvo = None
            if alvo is not None and alvo.exists():
                shutil.rmtree(alvo, ignore_errors=True)
            if anterior and Path(anterior).is_dir():
                shutil.copytree(anterior, alvo, dirs_exist_ok=True)
                shutil.rmtree(anterior, ignore_errors=True)
        elif anterior and Path(anterior).is_dir():
            shutil.rmtree(anterior, ignore_errors=True)

        registro = {
            "id": deploy_id, "build_id": deploy["build_id"],
            "destino": destino or deploy["destino"], "estado": "revertido",
            "backup": caminho_banco,
        }
        self.db.execute(
            "INSERT OR REPLACE INTO deployments(id, build_id, destino, estado, backup) "
            "VALUES (?, ?, ?, ?, ?)",
            (registro["id"], registro["build_id"], registro["destino"],
             registro["estado"], registro["backup"]),
        )
        self.db.insert("audit_log", {"acao": "rollback", "alvo": deploy_id,
                                     "detalhes": "banco e arquivos restaurados"})
        return True

    # ---------- aprovação humana ----------

    def exigir_aprovacao(self, operacao: str) -> bool:
        """True somente se a operação sensível tiver aprovação humana registrada."""
        chave = _normalizar(operacao)
        if chave in _BLOQUEADAS:
            return chave in self._aprovacoes
        return True

    def registrar_aprovacao(self, operacao: str, evidencia: str) -> bool:
        """Registra aprovação humana explícita (evidência obrigatória)."""
        chave = _normalizar(operacao)
        if chave not in _BLOQUEADAS:
            raise ValueError("Operação não exige aprovação: " + str(operacao))
        if not isinstance(evidencia, str) or not evidencia.strip():
            raise ValueError("Evidência de aprovação humana obrigatória")
        self._aprovacoes.add(chave)
        self.db.insert("audit_log", {
            "acao": "aprovacao_humana", "alvo": chave,
            "detalhes": redact(evidencia.strip()),
        })
        return True
