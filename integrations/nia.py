# -*- coding: utf-8 -*-
"""Leitura segura da NIA pai: fingerprint e contrato por AST.

Este módulo nunca importa, executa ou escreve na NIA. As constantes são
extraídas de literais por ``ast`` com avaliador restrito (sem ``eval``/``exec``).
"""
from __future__ import annotations

import ast
import hashlib
from pathlib import Path

__all__ = ["NiaAdapter"]

_ARQUIVOS = (
    "core/niateck.py",
    "core/gestor_plugins.py",
    "core/plugin_sdk.py",
    "core/contrato_universal.py",
)
_SENTINELA = object()
_OPERADORES = {
    ast.Add: lambda a, b: a + b,
    ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b,
    ast.FloorDiv: lambda a, b: a // b,
}
_CONSTRUTORES = {"frozenset", "set", "tuple", "list"}


def _serializavel(valor):
    if isinstance(valor, (set, frozenset)):
        return [_serializavel(item) for item in sorted(valor, key=repr)]
    if isinstance(valor, (tuple, list)):
        return [_serializavel(item) for item in valor]
    if isinstance(valor, dict):
        return {str(chave): _serializavel(item) for chave, item in valor.items()}
    if isinstance(valor, (str, int, float, bool)) or valor is None:
        return valor
    return _SENTINELA


def _valor_seguro(no: ast.AST):
    """Avalia somente literais, operadores aritméticos e construtores inofensivos."""
    try:
        return ast.literal_eval(no)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        pass
    if isinstance(no, ast.BinOp) and type(no.op) in _OPERADORES:
        esquerda = _valor_seguro(no.left)
        direita = _valor_seguro(no.right)
        if (esquerda is not _SENTINELA and direita is not _SENTINELA
                and isinstance(esquerda, int) and isinstance(direita, int)):
            try:
                return _OPERADORES[type(no.op)](esquerda, direita)
            except (ArithmeticError, TypeError, ValueError):
                return _SENTINELA
        return _SENTINELA
    if isinstance(no, ast.UnaryOp) and isinstance(no.op, (ast.USub, ast.UAdd)):
        interno = _valor_seguro(no.operand)
        if isinstance(interno, int):
            return -interno if isinstance(no.op, ast.USub) else +interno
        return _SENTINELA
    if (isinstance(no, ast.Call) and isinstance(no.func, ast.Name)
            and no.func.id in _CONSTRUTORES and not no.keywords):
        itens = [_valor_seguro(arg) for arg in no.args]
        if any(item is _SENTINELA for item in itens):
            return _SENTINELA
        if len(itens) == 1 and isinstance(itens[0], (tuple, list, set, frozenset)):
            itens = list(itens[0])
        try:
            return {"frozenset": frozenset, "set": set,
                    "tuple": tuple, "list": list}[no.func.id](itens)
        except (TypeError, ValueError):
            return _SENTINELA
    return _SENTINELA


class NiaAdapter:
    """Adaptador somente leitura para o SDK/contrato real da NIA pai."""

    def __init__(self, nia_root, runner=None):
        self.nia_root = Path(nia_root).expanduser().resolve()
        self.runner = runner

    def caminho_instalacao(self) -> Path:
        return self.nia_root

    def disponivel(self) -> bool:
        return ((self.nia_root / "core").is_dir()
                and any((self.nia_root / rel).is_file() for rel in _ARQUIVOS))

    def fingerprint(self) -> dict:
        """SHA-256 dos arquivos existentes e um hash combinado determinístico."""
        arquivos: dict[str, str] = {}
        for rel in _ARQUIVOS:
            caminho = self.nia_root / rel
            if caminho.is_file():
                arquivos[Path(rel).name] = hashlib.sha256(caminho.read_bytes()).hexdigest()
        ordem = sorted(arquivos)
        combinado = hashlib.sha256(
            "\n".join(f"{nome}:{arquivos[nome]}" for nome in ordem).encode("utf-8")
        ).hexdigest()
        return {"nia_root": str(self.nia_root), "disponivel": bool(arquivos),
                "arquivos": {nome: arquivos[nome] for nome in ordem},
                "sha256": combinado}

    def contrato(self) -> dict:
        """Constantes de módulo extraídas por AST, sem import/exec."""
        por_arquivo: dict[str, dict] = {}
        constantes: dict[str, object] = {}
        erros: dict[str, str] = {}
        for rel in _ARQUIVOS:
            caminho = self.nia_root / rel
            if not caminho.is_file():
                continue
            nome = Path(rel).name
            try:
                arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=str(caminho))
            except (OSError, SyntaxError, UnicodeError, ValueError) as exc:
                erros[nome] = str(exc)
                continue
            encontradas: dict[str, object] = {}
            for no in arvore.body:
                alvos: list[ast.expr] = []
                valor: ast.expr | None = None
                if isinstance(no, ast.Assign):
                    alvos, valor = no.targets, no.value
                elif isinstance(no, ast.AnnAssign) and no.value is not None:
                    alvos, valor = [no.target], no.value
                if valor is None:
                    continue
                for alvo in alvos:
                    if not isinstance(alvo, ast.Name) or not alvo.id.isupper():
                        continue
                    convertido = _serializavel(_valor_seguro(valor))
                    if convertido is not _SENTINELA:
                        encontradas[alvo.id] = convertido
            por_arquivo[nome] = {chave: encontradas[chave] for chave in sorted(encontradas)}
            constantes.update(encontradas)
        return {"arquivos": {chave: por_arquivo[chave] for chave in sorted(por_arquivo)},
                "constantes": {chave: constantes[chave] for chave in sorted(constantes)},
                "erros": {chave: erros[chave] for chave in sorted(erros)}}
