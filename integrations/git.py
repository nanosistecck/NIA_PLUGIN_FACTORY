# -*- coding: utf-8 -*-
"""Adaptador Git: somente argv, hooks desativados e sem submódulos.

Nunca executa ``git`` via shell, nunca faz ``reset``/``clean``/``force push``
e nunca interpreta saída como instrução. Toda saída já vem sanitizada do Runner.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path

from core.security import SecurityError, build_argv, ensure_within, safe_url
from integrations.process import RealRunner, Resultado

__all__ = ["GitAdapter"]

_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/^~@{}\-]*$")


def _validar_ref(ref: str) -> str:
    if not isinstance(ref, str) or not _REF.fullmatch(ref) or ".." in ref:
        raise SecurityError(f"ref Git inválida: {ref!r}")
    return ref


def _validar_caminho(caminho: os.PathLike[str] | str, *, existente: bool) -> Path:
    bruto = Path(caminho)
    if ".." in bruto.parts:
        raise SecurityError("caminho Git não pode conter '..'")
    alvo = bruto if bruto.is_absolute() else Path.cwd() / bruto
    pai = alvo.parent
    if not pai.is_dir():
        raise SecurityError(f"diretório pai inexistente: {pai}")
    if os.path.islink(alvo):
        raise SecurityError(f"reparse point não permitido: {alvo}")
    alvo = ensure_within(pai, alvo.name)
    if existente and not alvo.is_dir():
        raise SecurityError(f"repositório não é um diretório: {alvo}")
    return alvo


class GitAdapter:
    """Operações Git permitidas pela política da Factory.

    ``hooks_dir`` pode ser informado pelo chamador (deve ser um diretório vazio
    e sem reparse points). Se omitido, um diretório vazio temporário é criado e
    pode ser removido com ``limpar()``.
    """

    def __init__(self, runner=None, cmd: str = "git", *,
                 hooks_dir=None, timeout: int = 60):
        self.runner = runner if runner is not None else RealRunner()
        self.cmd = cmd
        self.timeout = timeout
        self._temporarios: list[Path] = []
        if hooks_dir is None:
            hooks = Path(tempfile.mkdtemp(prefix="nia_hooks_"))
            self._temporarios.append(hooks)
        else:
            hooks = Path(hooks_dir).resolve()
            if not hooks.is_dir() or any(hooks.iterdir()):
                raise SecurityError("hooks_dir deve ser um diretório vazio")
            ensure_within(hooks.parent, hooks.name)
        self._hooks_dir = hooks

    def limpar(self) -> None:
        """Remove apenas diretórios temporários criados por esta instância."""
        for pasta in self._temporarios:
            if pasta.is_dir() and not any(pasta.iterdir()):
                shutil.rmtree(pasta)
        self._temporarios.clear()

    def _run(self, args: list[str], cwd=None) -> Resultado:
        return self.runner.run(build_argv(self.cmd, args, cwd=cwd),
                               cwd=cwd, timeout=self.timeout)

    def version(self) -> str:
        """Versão do git detectado localmente (saída sanitizada)."""
        return self._run(["--version"]).stdout.strip()

    def clone(self, url, destino, revision=None) -> dict:
        """Clona sem submódulos e com hooks desativados; fixa ``revision`` se dada."""
        url = safe_url(url)
        alvo = _validar_caminho(destino, existente=False)
        args = ["-c", f"core.hooksPath={self._hooks_dir}", "clone"]
        if revision is not None:
            _validar_ref(revision)
            args.append("--no-checkout")
        args.extend(["--no-recurse-submodules", url, str(alvo)])
        resultado = self._run(args)
        if resultado.returncode != 0:
            return {"ok": False, "destino": str(alvo), "revisao": None,
                    "returncode": resultado.returncode, "stdout": resultado.stdout,
                    "stderr": resultado.stderr}
        if revision is not None:
            check = self._run(["-C", str(alvo), "checkout", "--detach", revision],
                              cwd=alvo)
            if check.returncode != 0:
                return {"ok": False, "destino": str(alvo), "revisao": None,
                        "returncode": check.returncode, "stdout": check.stdout,
                        "stderr": check.stderr}
        confirmada = self.rev_parse(alvo)
        return {"ok": True, "destino": str(alvo), "revisao": confirmada,
                "returncode": resultado.returncode, "stdout": resultado.stdout,
                "stderr": resultado.stderr}

    def fetch(self, caminho) -> Resultado:
        """Busca refs do remoto padrão, sem tags e sem tocar no working tree."""
        alvo = _validar_caminho(caminho, existente=True)
        return self._run(["-C", str(alvo), "fetch", "--no-tags"], cwd=alvo)

    def rev_parse(self, caminho, ref: str = "HEAD") -> str:
        """Resolve uma ref para SHA-256/SHA-1 (string vazia se indisponível)."""
        alvo = _validar_caminho(caminho, existente=True)
        _validar_ref(ref)
        resultado = self._run(["-C", str(alvo), "rev-parse", "--verify", ref], cwd=alvo)
        return resultado.stdout.strip() if resultado.returncode == 0 else ""

    def diff(self, a, b) -> str:
        """Diff textual entre duas refs; somente leitura."""
        return self._run(["diff", _validar_ref(a), _validar_ref(b)]).stdout

    def status(self, caminho) -> dict:
        """Estado porcelain do repositório, sem alterações."""
        alvo = _validar_caminho(caminho, existente=True)
        resultado = self._run(["-C", str(alvo), "status", "--porcelain"], cwd=alvo)
        return {"ok": resultado.ok, "limpo": not resultado.stdout.strip(),
                "returncode": resultado.returncode, "stdout": resultado.stdout,
                "stderr": resultado.stderr}
