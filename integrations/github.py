# -*- coding: utf-8 -*-
"""Adaptador GitHub via CLI oficial ``gh`` detectada localmente.

Nenhuma operação de escrita/publicação é executada sem aprovação humana
explícita. Sem ``gh``, ``disponivel()`` é ``False`` e nada é instalado.
"""
from __future__ import annotations

import json
import re

from core.security import SecurityError, build_argv
from integrations.process import RealRunner, Resultado

__all__ = ["GitHubAdapter"]

_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/\-]*$")


def _validar_texto(valor: str, campo: str) -> str:
    if not isinstance(valor, str) or "\x00" in valor:
        raise SecurityError(f"{campo} inválido")
    return valor


def _validar_ref(ref: str) -> str:
    if not isinstance(ref, str) or not _REF.fullmatch(ref) or ".." in ref:
        raise SecurityError(f"ref GitHub inválida: {ref!r}")
    return ref


class GitHubAdapter:
    """Somente leitura, exceto ``issue_criar`` com ``aprovado=True``."""

    def __init__(self, runner=None, cmd: str = "gh", *, timeout: int = 60):
        self.runner = runner if runner is not None else RealRunner()
        self.cmd = cmd
        self.timeout = timeout

    def _run(self, args: list[str]) -> Resultado:
        return self.runner.run(build_argv(self.cmd, args), timeout=self.timeout)

    def disponivel(self) -> bool:
        """Verifica ``gh --version`` local; nunca instala nem configura nada."""
        try:
            resultado = self._run(["--version"])
        except (OSError, SecurityError):
            return False
        return resultado.returncode == 0 and bool(resultado.stdout.strip())

    def _repositorio(self, repo=None) -> str:
        if repo is not None:
            if not _REPO.fullmatch(str(repo)):
                raise SecurityError(f"repositório inválido: {repo!r}")
            return str(repo)
        resposta = self._run(["repo", "view", "--json", "nameWithOwner",
                              "--jq", ".nameWithOwner"])
        encontrado = resposta.stdout.strip().strip('"')
        if resposta.returncode != 0 or not _REPO.fullmatch(encontrado):
            raise SecurityError("repositório padrão do gh não pôde ser determinado")
        return encontrado

    def compare(self, base, head) -> dict:
        """Comparação read-only entre refs via ``gh api``."""
        if not self.disponivel():
            return {"ok": False, "motivo": "gh indisponível", "dados": None}
        base, head = _validar_ref(base), _validar_ref(head)
        repo = self._repositorio()
        resposta = self._run(["api", f"repos/{repo}/compare/{base}...{head}"])
        dados = None
        if resposta.returncode == 0:
            try:
                dados = json.loads(resposta.stdout)
            except (TypeError, ValueError):
                dados = None
        return {"ok": resposta.returncode == 0 and dados is not None,
                "motivo": "", "dados": dados, "stdout": resposta.stdout,
                "stderr": resposta.stderr, "returncode": resposta.returncode}

    def issue_criar(self, titulo, corpo="", *, aprovado: bool = False, repo=None) -> dict:
        """Cria issue SOMENTE com ``aprovado=True`` (aprovação humana explícita)."""
        titulo = _validar_texto(titulo, "título")
        corpo = _validar_texto(corpo, "corpo")
        if not aprovado:
            return {"ok": False, "motivo": "aprovação humana explícita necessária",
                    "publicado": False}
        if not self.disponivel():
            return {"ok": False, "motivo": "gh indisponível", "publicado": False}
        repositorio = self._repositorio(repo)
        resposta = self._run(["issue", "create", "--title", titulo, "--body", corpo,
                              "--repo", repositorio])
        return {"ok": resposta.returncode == 0, "motivo": "",
                "publicado": resposta.returncode == 0, "stdout": resposta.stdout,
                "stderr": resposta.stderr, "returncode": resposta.returncode}
