# -*- coding: utf-8 -*-
"""Extrai capacidades de código-fonte por AST, sem importar/executar nada.

Nenhuma função é omitida silenciosamente: o que não possui marcamento explícito
é registrado como ``nao_suportada`` com motivo.
"""
from __future__ import annotations

from ast import Import, ImportFrom, FunctionDef, AsyncFunctionDef, Name, Attribute, parse, walk
from dataclasses import dataclass
from pathlib import Path

from core.security import ensure_within

__all__ = ["ExtratorCapacidades", "RelatorioCapacidades"]

_MARCADORES = frozenset({"capability", "registrar", "nia_capability", "plugin_capability"})


@dataclass(frozen=True)
class RelatorioCapacidades:
    capacidades: tuple[dict, ...] = ()
    dependencias: tuple[str, ...] = ()
    arquivos: tuple[str, ...] = ()
    omitidas: tuple[dict, ...] = ()

    @property
    def completo(self) -> bool:
        return not self.omitidas


def _nome_decorador(no) -> str:
    if isinstance(no, Name):
        return no.id
    if isinstance(no, Attribute):
        return no.attr
    return ""


class ExtratorCapacidades:
    """Lê arquivos Python localizados dentro de uma raiz permitida."""

    def __init__(self, raiz: Path):
        self.raiz = Path(raiz).resolve()

    def extrair(self, caminho: Path | None = None) -> RelatorioCapacidades:
        alvo = ensure_within(self.raiz, caminho or self.raiz)
        arquivos = ([alvo] if alvo.is_file() else
                    sorted(p for p in alvo.rglob("*.py") if p.is_file()))
        capacidades: list[dict] = []
        dependencias: set[str] = set()
        omitidas: list[dict] = []
        rotulos: list[str] = []

        for arquivo in arquivos:
            try:
                arvore = parse(arquivo.read_text(encoding="utf-8"), filename=str(arquivo))
            except (OSError, SyntaxError, UnicodeDecodeError):
                omitidas.append({"arquivo": str(arquivo), "motivo": "fonte ilegível"})
                continue
            rotulos.append(str(arquivo.relative_to(self.raiz)).replace("\\", "/"))
            for no in walk(arvore):
                if isinstance(no, Import):
                    dependencias.update(a.name.split(".")[0] for a in no.names)
                elif isinstance(no, ImportFrom) and no.module:
                    dependencias.add(no.module.split(".")[0])
                elif isinstance(no, (FunctionDef, AsyncFunctionDef)):
                    marcado = any(_nome_decorador(d) in _MARCADORES
                                  for d in no.decorator_list)
                    registro = {
                        "id": no.name,
                        "arquivo": str(arquivo.relative_to(self.raiz)).replace("\\", "/"),
                        "linha": no.lineno,
                        "status": "suportada" if marcado else "nao_suportada",
                        "motivo": "" if marcado else "sem marcador de capacidade",
                    }
                    (capacidades if marcado else omitidas).append(registro)
        return RelatorioCapacidades(
            tuple(capacidades), tuple(sorted(dependencias)), tuple(rotulos), tuple(omitidas))
