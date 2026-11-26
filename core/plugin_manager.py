# -*- coding: utf-8 -*-
"""Catálogo, instalação experimental, backup, smoke test e rollback.

A instalação usa sempre um adaptador injetado (ou um adaptador local que só
escreve dentro da Factory). Nada é copiado para a NIA sem aprovação humana
explícita; produção exige ``aprovacao='APROVAR'``.
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any
from uuid import uuid4

from core.security import ensure_within, redact

__all__ = ["AdaptadorDeployment", "PluginManager"]


class AdaptadorDeployment:
    """Adaptador local: backup do banco + staging, sem tocar a NIA."""

    def __init__(self, db, settings):
        self.db = db
        self.settings = settings

    def preparar(self, build_id: str) -> dict:
        build = self.db.get("builds", build_id)
        if build is None:
            raise ValueError("build inexistente")
        deploy_id = f"dep_{build_id}_{uuid4().hex[:8]}"
        backup = self.settings.backups_dir / f"pre-{deploy_id}.sqlite"
        self.db.backup(backup)
        staging = self.settings.workspaces_dir / "deploy" / deploy_id
        staging.mkdir(parents=True, exist_ok=True)
        origem = self.settings.builds_dir / f"{build_id}.niateck"
        if origem.is_file():
            shutil.copy2(origem, staging / origem.name)
        self.db.insert("deployments", {
            "id": deploy_id,
            "build_id": build_id,
            "destino": str(staging),
            "estado": "preparado",
            "backup": str(backup),
        })
        return {
            "id": deploy_id,
            "backup": str(backup),
            "destino": str(staging),
            "estado": "preparado",
        }

    def smoke_test(self, deploy_id: str) -> dict:
        """Verifica o artefato em staging por hash; não executa código externo."""
        deploy = self.db.get("deployments", deploy_id)
        if deploy is None:
            return {"ok": False, "motivos": ["deployment inexistente"]}
        pasta = Path(deploy["destino"])
        artefatos = list(pasta.glob("*.niateck")) if pasta.is_dir() else []
        if not artefatos:
            return {"ok": False, "motivos": ["artefato ausente no staging"]}
        build = self.db.get("builds", deploy["build_id"])
        if build is not None:
            encontrado = hashlib.sha256(artefatos[0].read_bytes()).hexdigest()
            if encontrado != build["sha256"]:
                return {"ok": False, "motivos": ["hash do artefato não confere"]}
        return {"ok": True, "motivos": []}

    def instalar_experimental(self, deploy_id: str) -> dict:
        deploy = self.db.get("deployments", deploy_id)
        if deploy is None:
            return {"ok": False, "motivos": ["deployment inexistente"]}
        smoke = self.smoke_test(deploy_id)
        if not smoke.get("ok"):
            return {"ok": False, "motivos": smoke.get("motivos") or ["smoke test falhou"]}
        self.db.update("deployments", deploy_id, {"estado": "instalado"})
        return {"ok": True, "deploy_id": deploy_id, "destino": deploy["destino"],
                "motivos": []}

    def ativar(self, deploy_id: str) -> bool:
        return bool(self.db.update("deployments", deploy_id, {"estado": "ativo"}))

    def desativar(self, deploy_id: str) -> bool:
        return bool(self.db.update("deployments", deploy_id, {"estado": "inativo"}))

    def rollback(self, deploy_id: str) -> bool:
        """Reverte o estado e limpa o staging; não restaura o banco sem aprovação."""
        deploy = self.db.get("deployments", deploy_id)
        if deploy is None:
            return False
        destino = ensure_within(self.settings.workspaces_dir, Path(deploy["destino"]))
        if destino.is_dir():
            for filho in destino.iterdir():
                if filho.is_file():
                    filho.unlink()
        self.db.update("deployments", deploy_id, {"estado": "revertido"})
        return True


class PluginManager:
    """Gerencia o ciclo de vida de plugins instalados experimentalmente."""

    def __init__(self, db, settings, nia=None, deployment=None):
        self.db = db
        self.settings = settings
        self.nia = nia
        self.deployment = deployment if deployment is not None else AdaptadorDeployment(db, settings)

    def catalogo(self) -> list[dict]:
        linhas = self.db.query(
            "SELECT b.*, (SELECT d.estado FROM deployments d WHERE d.build_id = b.id "
            "ORDER BY d.criado_em DESC LIMIT 1) AS estado "
            "FROM builds b ORDER BY b.created_at DESC")
        return [{
            "build_id": linha["id"],
            "plugin_id": linha["plugin_id"],
            "version": linha["version"],
            "sha256": linha["sha256"],
            "status": linha["status"],
            "estado": linha.get("estado"),
        } for linha in linhas]

    def _deploy_do_plugin(self, plugin_id: str) -> dict | None:
        linhas = self.db.query(
            "SELECT d.* FROM deployments d JOIN builds b ON b.id = d.build_id "
            "WHERE b.plugin_id = ? ORDER BY d.criado_em DESC", (plugin_id,))
        return linhas[-1] if linhas else None

    def instalar_experimental(self, build_id: str, *, producao: bool = False,
                              aprovacao: str | None = None) -> dict:
        """Prepara backup, executa smoke test e instala via adaptador injetado."""
        build = self.db.get("builds", build_id)
        if build is None:
            return {"sucesso": False, "motivos": ["build inexistente"]}
        if producao and aprovacao != "APROVAR":
            return {
                "sucesso": False,
                "motivos": ["aprovação humana explícita exigida para instalação em produção"],
            }
        try:
            preparado = self.deployment.preparar(build_id)
        except (OSError, ValueError) as exc:
            return {"sucesso": False, "motivos": [redact(str(exc))]}
        if not preparado.get("backup"):
            return {"sucesso": False, "motivos": ["backup ausente; instalação bloqueada"]}
        deploy_id = preparado.get("id") or ""
        smoke = self.deployment.smoke_test(deploy_id)
        if not smoke.get("ok"):
            self.deployment.rollback(deploy_id)
            return {"sucesso": False, "deploy_id": deploy_id,
                    "motivos": smoke.get("motivos") or ["smoke test falhou"]}
        instalado = self.deployment.instalar_experimental(deploy_id)
        if not instalado.get("ok"):
            self.deployment.rollback(deploy_id)
            return {"sucesso": False, "deploy_id": deploy_id,
                    "motivos": instalado.get("motivos") or ["instalação recusada"]}
        self.db.update("builds", build_id, {"status": "instalado"})
        return {
            "sucesso": True,
            "deploy_id": deploy_id,
            "backup": preparado["backup"],
            "destino": preparado.get("destino"),
            "smoke_test": smoke,
            "producao": bool(producao),
            "motivos": [],
        }

    def ativar(self, plugin_id: str) -> bool:
        deploy = self._deploy_do_plugin(plugin_id)
        if deploy is None:
            return False
        if hasattr(self.deployment, "ativar"):
            return bool(self.deployment.ativar(deploy["id"]))
        return bool(self.db.update("deployments", deploy["id"], {"estado": "ativo"}))

    def desativar(self, plugin_id: str) -> bool:
        deploy = self._deploy_do_plugin(plugin_id)
        if deploy is None:
            return False
        if hasattr(self.deployment, "desativar"):
            return bool(self.deployment.desativar(deploy["id"]))
        return bool(self.db.update("deployments", deploy["id"], {"estado": "inativo"}))

    def reparar(self, plugin_id: str) -> bool:
        """Só reapresenta o plugin se compatibilidade e smoke test permitirem."""
        registros = self.db.query(
            "SELECT status FROM compatibility WHERE plugin_id = ?", (plugin_id,))
        if any(item.get("status") in {"incompativel", "nao_testado"} for item in registros):
            return False
        deploy = self._deploy_do_plugin(plugin_id)
        if deploy is None or not hasattr(self.deployment, "smoke_test"):
            return False
        return bool(self.deployment.smoke_test(deploy["id"]).get("ok"))

    def remover(self, plugin_id: str, *, confirmacao: str | None = None) -> bool:
        """Remoção exige confirmação explícita e nunca apaga dados do usuário."""
        if confirmacao != "REMOVER":
            return False
        for deploy in self.db.query(
                "SELECT d.id FROM deployments d JOIN builds b ON b.id = d.build_id "
                "WHERE b.plugin_id = ?", (plugin_id,)):
            self.db.update("deployments", deploy["id"], {"estado": "removido"})
        self.db.execute("UPDATE builds SET status = 'removido' WHERE plugin_id = ?",
                        (plugin_id,))
        return True

    def rollback(self, deployment_id: str) -> bool:
        if hasattr(self.deployment, "rollback"):
            ok = bool(self.deployment.rollback(deployment_id))
        else:
            ok = bool(self.db.update("deployments", deployment_id, {"estado": "revertido"}))
        if ok:
            self.db.update("deployments", deployment_id, {"estado": "revertido"})
        return ok
