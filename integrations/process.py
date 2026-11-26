# -*- coding: utf-8 -*-
"""Execução de subprocessos com argv, sem shell e com saída sanitizada.

Nenhuma função desta unidade interpulta strings em linhas de comando. Todo
comando é uma tupla de argumentos validada por ``core.security.build_argv``.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from core.security import SecurityError, build_argv, redact

__all__ = ["FakeRunner", "RealRunner", "Resultado", "Runner"]


@dataclass
class Resultado:
    """Resultado mínimo e serializável de um subprocesso."""

    returncode: int
    stdout: str = ""
    stderr: str = ""

    @property
    def ok(self) -> bool:
        return self.returncode == 0


@runtime_checkable
class Runner(Protocol):
    """Contrato de execução injetável em todos os adaptadores."""

    def run(self, argv: tuple[str, ...], cwd=None, timeout: int = 60) -> Resultado:
        ...


def validar_argv(argv: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """Valida argv completo (programa + argumentos) sem shell."""
    if not isinstance(argv, (tuple, list)) or not argv:
        raise SecurityError("argv deve ser uma tupla não vazia")
    return build_argv(argv[0], argv[1:])


def validar_cwd(cwd: os.PathLike[str] | str | None) -> Path | None:
    """Diretorio de trabalho deve existir, ser diretório e não conter travessia/reparse."""
    if cwd is None:
        return None
    bruto = Path(cwd)
    if ".." in bruto.parts:
        raise SecurityError("cwd não pode conter '..'")
    alvo = bruto if bruto.is_absolute() else Path.cwd() / bruto
    try:
        resolvido = alvo.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise SecurityError(f"cwd inexistente ou inválido: {alvo}") from exc
    if not resolvido.is_dir():
        raise SecurityError(f"cwd não é diretório: {resolvido}")
    if os.path.islink(resolvido):
        raise SecurityError(f"reparse point não permitido no cwd: {resolvido}")
    return resolvido


class RealRunner:
    """Executa subprocessos reais com ``shell=False`` e saída sanitizada."""

    def run(self, argv: tuple[str, ...], cwd=None, timeout: int = 60) -> Resultado:
        argv = validar_argv(argv)
        diretorio = validar_cwd(cwd)
        # No Windows, npm instala shims .CMD/.PS1; .PS1 não é executável por
        # CreateProcess. which() resolve o executável oficial sem usar shell.
        executavel = shutil.which(argv[0]) or argv[0]
        argv_exec = build_argv(executavel, argv[1:])
        try:
            concluido = subprocess.run(
                argv_exec,
                shell=False,
                capture_output=True,
                text=True,
                cwd=str(diretorio) if diretorio else None,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            parcial = exc.stdout if isinstance(exc.stdout, str) else ""
            return Resultado(124, redact(parcial), redact(f"timeout após {timeout}s"))
        except OSError as exc:
            return Resultado(127, "", redact(str(exc)))
        return Resultado(
            concluido.returncode,
            redact(concluido.stdout or ""),
            redact(concluido.stderr or ""),
        )


class FakeRunner:
    """Runner determinístico para testes.

    ``respostas`` aceita tuplas exatas de argv como chave (recomendado) ou
    strings que são procuradas nos argumentos; o valor pode ser ``str``,
    ``Resultado`` ou ``None``. Sem resposta correspondente devolve um
    ``Resultado(0, "", "")`` — resposta padrão segura para testes.
    """

    def __init__(self, respostas: dict | None = None, *, padrao=None):
        self.respostas: dict = dict(respostas or {})
        self.padrao = padrao if isinstance(padrao, Resultado) else Resultado(
            0, str(padrao or ""), "")
        self.chamadas: list[dict] = []

    def run(self, argv: tuple[str, ...], cwd=None, timeout: int = 60) -> Resultado:
        argv = validar_argv(argv)
        self.chamadas.append({
            "argv": argv,
            "cwd": str(cwd) if cwd is not None else None,
            "timeout": timeout,
        })
        resposta = self._escolher(argv)
        if isinstance(resposta, Resultado):
            base = resposta
        elif resposta is None:
            base = self.padrao
        else:
            base = Resultado(0, str(resposta), "")
        return Resultado(base.returncode, redact(base.stdout), redact(base.stderr))

    def _escolher(self, argv: tuple[str, ...]):
        if argv in self.respostas:
            return self.respostas[argv]
        candidatos = [
            (len(chave), chave, valor)
            for chave, valor in self.respostas.items()
            if isinstance(chave, str) and any(chave in argumento for argumento in argv)
        ]
        if candidatos:
            return max(candidatos, key=lambda item: item[0])[2]
        return None
