# -*- coding: utf-8 -*-
"""Configuração persistente da Factory (sem segredos)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from services.checkpoints import atomic_write_json
from services.database import Database

__all__ = ["Settings"]

_PADRAO: dict[str, Any] = {
    "opencode_cmd": "opencode",
    "theme": "dark",
    "nia_root": None,
    "upstream_urls": [],
    "watcher_debounce": 0.8,
    # Enquanto a NIA adapta o contrato de plugins, nada é instalado nela.
    "instalacao_experimental_habilitada": False,
}


class Settings:
    """Conjunto de caminhos e preferências. Tudo dentro da raiz da Factory."""

    def __init__(self, root: os.PathLike[str] | str, **overrides: Any):
        self.root = Path(root).resolve()
        dados = {**_PADRAO, **overrides}
        self.data_dir = self.root / "data"
        self.database_path = self.root / "database" / "factory.sqlite"
        self.repositories_dir = self.root / "repositories"
        self.workspaces_dir = self.root / "workspaces"
        self.builds_dir = self.root / "builds"
        self.backups_dir = self.root / "backups"
        self.logs_dir = self.root / "logs"
        self.config_dir = self.root / "config"
        self.opencode_cmd = str(dados["opencode_cmd"])
        self.theme = str(dados["theme"])
        self.watcher_debounce = float(dados["watcher_debounce"])
        self.instalacao_experimental_habilitada = bool(
            dados["instalacao_experimental_habilitada"])
        self.upstream_urls = list(dados["upstream_urls"])
        nia = dados.get("nia_root")
        self.nia_root = Path(nia).resolve() if nia else self.root.parent
        self._arquivo = self.config_dir / "settings.json"

    @classmethod
    def load(cls, root: os.PathLike[str] | str | None = None) -> "Settings":
        raiz = Path(root).resolve() if root else Path(__file__).resolve().parents[1]
        caminho = raiz / "config" / "settings.json"
        dados: dict[str, Any] = {}
        if caminho.is_file():
            try:
                carregado = json.loads(caminho.read_text(encoding="utf-8"))
                if isinstance(carregado, dict):
                    dados = {k: v for k, v in carregado.items() if k in _PADRAO}
            except (OSError, ValueError):
                dados = {}
        return cls(raiz, **dados)

    def save(self) -> None:
        dados = {
            "opencode_cmd": self.opencode_cmd,
            "theme": self.theme,
            "nia_root": str(self.nia_root),
            "upstream_urls": self.upstream_urls,
            "watcher_debounce": self.watcher_debounce,
            "instalacao_experimental_habilitada": self.instalacao_experimental_habilitada,
        }
        atomic_write_json(self._arquivo, dados)

    def banco(self) -> Database:
        banco = Database(self.database_path)
        banco.migrate()
        return banco

    def preparar_diretorios(self) -> None:
        for pasta in (self.data_dir, self.repositories_dir, self.workspaces_dir,
                      self.builds_dir, self.backups_dir, self.logs_dir, self.config_dir,
                      self.database_path.parent):
            pasta.mkdir(parents=True, exist_ok=True)
