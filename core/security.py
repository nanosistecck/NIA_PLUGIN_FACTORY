# -*- coding: utf-8 -*-
"""Política de segurança aplicável a toda a Factory.

Fail-closed: caminhos fora da raiz, reparse points, URLs com credenciais e
segredos em texto são recusados. Subprocessos são sempre listas de argumentos,
nunca linhas de comando com shell.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
from urllib.parse import urlparse

__all__ = ["SecurityError", "build_argv", "ensure_within", "redact", "safe_url"]

_SCHEMAS = frozenset({"http", "https"})
_PADROES = (
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9._\-]{16,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"(?i)\b(token|password|senha|api[_-]?key|secret)\s*[:=]\s*\S+"),
)


class SecurityError(ValueError):
    """Operação recusada pela política de segurança."""


def ensure_within(root: os.PathLike[str] | str,
                  candidate: os.PathLike[str] | str) -> Path:
    """Resolve *candidate* e garante que está dentro de *root*.

    Também rejeita qualquer componente que seja link simbólico/junction.
    """
    raiz = Path(root).resolve()
    bruto = Path(candidate)
    alvo = bruto.resolve() if bruto.is_absolute() else (raiz / bruto).resolve()
    try:
        relativo = alvo.relative_to(raiz)
    except ValueError as exc:
        raise SecurityError(f"caminho fora da raiz permitida: {alvo}") from exc
    atual = raiz
    for parte in relativo.parts:
        atual = atual / parte
        if os.path.islink(atual):
            raise SecurityError(f"reparse point não permitido: {atual}")
    return alvo


def safe_url(url: str) -> str:
    """Aceita apenas URLs http/https sem credenciais embutidas."""
    if not isinstance(url, str) or not url.strip():
        raise SecurityError("URL ausente")
    analise = urlparse(url.strip())
    if analise.scheme.lower() not in _SCHEMAS:
        raise SecurityError(f"esquema de URL não permitido: {analise.scheme!r}")
    if not analise.hostname:
        raise SecurityError("URL sem host")
    if "@" in analise.netloc or analise.username or analise.password:
        raise SecurityError("credenciais em URL não são permitidas")
    return url.strip()


def build_argv(program: str, args: list[str] | tuple[str, ...],
               *, cwd: os.PathLike[str] | str | None = None) -> tuple[str, ...]:
    """Constrói argv para ``subprocess`` sem shell e sem bytes NUL."""
    if not isinstance(program, str) or not program.strip():
        raise SecurityError("programa inválido")
    partes: list[str] = [program]
    for item in args:
        if not isinstance(item, str) or "\x00" in item:
            raise SecurityError("argumento inválido para subprocesso")
        partes.append(item)
    if cwd is not None:
        Path(cwd)
    return tuple(partes)


def redact(texto: str) -> str:
    """Remove padrões de credenciais de texto destinado a logs/relatórios."""
    if not isinstance(texto, str):
        return ""
    limpo = texto
    for padrao in _PADROES:
        limpo = padrao.sub("[REDACTED]", limpo)
    return limpo
