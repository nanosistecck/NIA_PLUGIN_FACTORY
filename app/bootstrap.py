# -*- coding: utf-8 -*-
"""Injeção de dependências da Factory (domain + serviços + adaptadores)."""
from __future__ import annotations

from pathlib import Path
import platform

from app.config import Settings
from app.lifecycle import Desligamento, InstanciaUnica
from app.logging_setup import configurar_logs

from core.build_engine import BuildEngine
from core.compatibility_engine import CompatibilityEngine
from core.plugin_manager import PluginManager
from core.progress_engine import ProgressEngine
from core.project_manager import ProjectManager
from core.prompt_engine import PromptEngine
from core.queue_engine import QueueEngine
from core.repository_manager import RepositoryManager
from core.update_engine import UpdateEngine
from core.version_engine import VersionEngine

from integrations.git import GitAdapter
from integrations.github import GitHubAdapter
from integrations.nia import NiaAdapter
from integrations.opencode import OpenCodeAdapter
from integrations.process import RealRunner

from services.deployment import Deployment
from services.monitoring import Monitor
from services.recovery import Recovery
from services.validation import ValidadorPacote


class FactoryContext:
    """Container único passado para as páginas da interface."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.load()
        self.settings.preparar_diretorios()
        self.logger = configurar_logs(self.settings.logs_dir)
        self.db = self.settings.banco()
        self.desligamento = Desligamento()
        self.instancia = InstanciaUnica(self.settings.config_dir / "factory.lock")

        self.runner = RealRunner()
        self.git = GitAdapter(self.runner)
        self.opencode = OpenCodeAdapter(self.runner, cmd=self.settings.opencode_cmd)
        self.nia = NiaAdapter(self.settings.nia_root, self.runner)
        self.github = GitHubAdapter(self.runner)
        self.validador = ValidadorPacote()

        self.projetos = ProjectManager(self.db, self.settings)
        self.repositorios = RepositoryManager(self.db, self.settings, self.git)
        self.fila = QueueEngine(self.db)
        self.prompts = PromptEngine(self.db, self.settings)
        self.progresso = ProgressEngine(self.db, self.settings)
        self.builds = BuildEngine(self.db, self.settings, self.validador)
        self.compatibilidade = CompatibilityEngine(self.db, self.settings, self.nia)
        self.atualizacoes = UpdateEngine(self.db, self.settings, self.nia, self.git, self.github)
        self.versoes = VersionEngine(self.db, self.settings)
        self.monitor = Monitor(self.db, self.settings)
        self.deployment = Deployment(self.db, self.settings, self.nia, self.runner)
        self.recovery = Recovery(self.db, self.settings)
        self.plugins = PluginManager(self.db, self.settings, self.nia, self.deployment)

        self.desligamento.registrar(self.monitor.parar)
        self.desligamento.registrar(self.db.close)
        self.desligamento.registrar(self.instancia.liberar)

    @property
    def raiz(self) -> Path:
        return self.settings.root

    def diagnose(self) -> dict:
        """Estado real das ferramentas, sem executar código externo não confiável."""
        return {
            "raiz": str(self.raiz),
            "python": platform.python_version(),
            "git": self.git.version(),
            "opencode": self.opencode.version(),
            "nia_disponivel": self.nia.disponivel(),
            "fingerprint_nia": self.nia.fingerprint(),
            "github_disponivel": self.github.disponivel(),
            "banco": str(self.settings.database_path),
            "integridade": self.recovery.verificar_integridade(),
        }
