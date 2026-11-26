# -*- coding: utf-8 -*-
"""Modelos Pydantic versionados da Factory.

Os campos obrigatórios e o ``schema_version`` seguem os JSON Schema em
``contracts/``. Nenhum modelo aqui executa código externo.
"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic import ValidationError

__all__ = [
    "Build",
    "Capability",
    "Event",
    "Job",
    "Project",
    "Repository",
    "Session",
    "ValidationError",
]

_ID = r"^[a-z][a-z0-9_]{0,63}$"
_SEMVER = r"^\d+\.\d+\.\d+$"
_SHA256 = r"^[0-9a-f]{64}$"


class _Contract(BaseModel):
    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)


class Project(_Contract):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=_ID)
    name: str = Field(min_length=1)
    repository: str = Field(min_length=1)
    revision: str = Field(min_length=1)
    status: str = "pending"


class Repository(_Contract):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=_ID)
    origem: str = Field(min_length=1)
    revisao: str = Field(min_length=1)
    state: str = "imported"
    tamanho: int = 0


class Capability(_Contract):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=_ID)
    description: str = Field(min_length=1)
    source: str = Field(min_length=1)
    status: str = "detectada"


class Job(_Contract):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=_ID)
    project_id: str = Field(pattern=_ID)
    phase: int = Field(ge=1, le=32)
    priority: int = Field(ge=0, le=10)
    status: str = "pending"
    worker: str | None = None
    attempts: int = 0


class Event(_Contract):
    schema_version: Literal[1] = 1
    event_id: str = Field(min_length=1)
    type: str = Field(min_length=1)
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: str | None = None


class Build(_Contract):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=_ID)
    plugin_id: str = Field(pattern=_ID)
    version: str = Field(pattern=_SEMVER)
    sha256: str = Field(pattern=_SHA256)
    status: str = "pending"


class Session(_Contract):
    schema_version: Literal[1] = 1
    id: str = Field(pattern=_ID)
    project_id: str = Field(pattern=_ID)
    opencode_session_id: str | None = None
    pid: int | None = None
    workspace: str | None = None
    state: str = "iniciada"


def validar_id(valor: str) -> bool:
    """Verifica o formato de identificador usado em pacotes e projetos."""
    return bool(re.fullmatch(_ID, valor or ""))
