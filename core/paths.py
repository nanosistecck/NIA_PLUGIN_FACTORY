# -*- coding: utf-8 -*-
"""Resolução e validação de caminhos do domínio da Factory.

Nenhuma função cria diretórios nem executa subprocessos. Caminhos fora da raiz
da Factory só são aceitos em importações locais explícitas (``permitir_fora``);
travessia explícita e reparse points são sempre recusados.
"""
from __future__ import annotations

import os
from pathlib import Path
import stat
from typing import Any

from core.models import validar_id
from core.security import SecurityError, ensure_within

__all__ = ["RAIZ_FACTORY", "staging_para", "validar_caminho_local", "workspace_para"]

RAIZ_FACTORY = Path(__file__).resolve().parents[1]
_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)


def _rejeitar_reparse(caminho: Path) -> None:
    """Verifica cada componente existente do caminho, sem seguir o link."""
    partes = caminho.parts
    if not partes:
        return
    atual = Path(partes[0])
    for parte in partes[1:]:
        atual = atual / parte
        try:
            informacoes = os.lstat(atual)
        except OSError:
            continue
        atributos = getattr(informacoes, "st_file_attributes", 0)
        if os.path.islink(atual) or (_REPARSE and atributos & _REPARSE):
            raise SecurityError("reparse point não permitido no caminho")


def validar_caminho_local(caminho: os.PathLike[str] | str, *,
                          permitir_fora: bool = False) -> Path:
    """Valida um caminho local, devolvendo-o resolvido.

    - ``..`` é recusado sempre (travessia explícita);
    - reparse points são recusados sempre;
    - fora da raiz da Factory exige ``permitir_fora=True``.
    """
    if isinstance(caminho, (bytes, bytearray)) or not isinstance(caminho, (str, os.PathLike)):
        raise SecurityError("caminho inválido")
    try:
        bruto = Path(caminho)
    except TypeError as exc:
        raise SecurityError("caminho inválido") from exc
    texto = str(bruto)
    if not texto.strip() or "\x00" in texto:
        raise SecurityError("caminho inválido")
    if ".." in bruto.parts:
        raise SecurityError("travessia de diretório não permitida")

    absoluto = bruto if bruto.is_absolute() else RAIZ_FACTORY / bruto
    _rejeitar_reparse(absoluto)
    if not permitir_fora:
        return ensure_within(RAIZ_FACTORY, bruto)
    return absoluto.resolve()


def _id_ou_erro(identificador: Any) -> str:
    if not isinstance(identificador, str) or not validar_id(identificador):
        raise ValueError("identificador inválido")
    return identificador


def workspace_para(settings: Any, project_id: str) -> Path:
    """Workspace isolado de um projeto, sempre dentro da raiz configurada."""
    identificador = _id_ou_erro(project_id)
    return ensure_within(settings.root, Path(settings.workspaces_dir) / identificador)


def staging_para(settings: Any, repo_id: str) -> Path:
    """Área de staging de um repositório, sempre dentro da raiz configurada."""
    identificador = _id_ou_erro(repo_id)
    return ensure_within(settings.root,
                         Path(settings.repositories_dir) / identificador / "staging")
