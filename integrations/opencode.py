# -*- coding: utf-8 -*-
"""Adaptador da CLI oficial do OpenCode.

As flags usadas são verificadas em ``opencode --help`` (detectado localmente).
Nunca simula teclado nem inventa IDs de sessão: ``sessao_id_de`` só devolve um
ID previamente obtido na listagem oficial da própria CLI.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from core.security import SecurityError, build_argv, ensure_within
from integrations.process import RealRunner, Resultado

__all__ = ["OpenCodeAdapter"]

_SECAO = re.compile(r"^[A-Z][A-Z ]{2,30}$")
_TOKEN_CURTO = re.compile(r"^-[A-Za-z]$")
_NOME = re.compile(r"^[A-Za-z][A-Za-z0-9_\-]*$")
_ID_SESSAO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]*$")


def _parse_help(texto: str) -> dict:
    """Extrai flags, aliases, subcomandos e argumentos do ``--help`` real."""
    flags: set[str] = set()
    aliases: dict[str, str] = {}
    subcomandos: set[str] = set()
    argumentos: set[str] = set()
    secao = ""
    for linha in (texto or "").splitlines():
        limpa = linha.strip()
        if not limpa:
            continue
        if _SECAO.fullmatch(limpa):
            secao = limpa
            continue
        cabecalho = re.split(r"\s{2,}", limpa, maxsplit=1)[0]
        if secao in {"FLAGS", "GLOBAL FLAGS"}:
            longos: list[str] = []
            curto: str | None = None
            for token in cabecalho.replace(",", " ").split():
                if token.startswith("--"):
                    longos.append(token.split("=", 1)[0])
                elif _TOKEN_CURTO.fullmatch(token):
                    curto = token
            flags.update(longos)
            if longos and curto:
                aliases[curto] = longos[0]
        elif secao == "SUBCOMMANDS":
            for token in cabecalho.replace(",", " ").split():
                if _NOME.fullmatch(token):
                    subcomandos.add(token)
        elif secao == "ARGUMENTS":
            token = cabecalho.split()[0]
            if _NOME.fullmatch(token):
                argumentos.add(token)
    return {
        "flags": tuple(sorted(flags)),
        "aliases": dict(sorted(aliases.items())),
        "subcomandos": tuple(sorted(subcomandos)),
        "argumentos": tuple(sorted(argumentos)),
    }


def _validar_workspace(workspace: os.PathLike[str] | str) -> Path:
    bruto = Path(workspace)
    if ".." in bruto.parts:
        raise SecurityError("workspace não pode conter '..'")
    alvo = bruto if bruto.is_absolute() else Path.cwd() / bruto
    if not alvo.is_dir():
        raise SecurityError(f"workspace não existe ou não é diretório: {alvo}")
    if os.path.islink(alvo):
        raise SecurityError(f"reparse point não permitido no workspace: {alvo}")
    return ensure_within(alvo.parent, alvo.name)


class OpenCodeAdapter:
    """Abre a TUI oficial com ``QProcess`` (fora desta unidade) via argv."""

    def __init__(self, runner=None, cmd: str = "opencode", *, timeout: int = 60):
        self.runner = runner if runner is not None else RealRunner()
        self.cmd = cmd
        self.timeout = timeout
        self._caps: dict | None = None
        self._ids_oficiais: set[str] = set()
        self.ultimo_limite = ""

    def _run(self, args: list[str], cwd=None) -> Resultado:
        return self.runner.run(build_argv(self.cmd, args, cwd=cwd),
                               cwd=cwd, timeout=self.timeout)

    def version(self) -> str:
        return self._run(["--version"]).stdout.strip()

    def capabilities(self) -> dict:
        """Flags/subcomandos reais, lidos de ``opencode --help`` (com cache)."""
        if self._caps is None:
            resultado = self._run(["--help"])
            dados = _parse_help(resultado.stdout)
            dados["disponivel"] = resultado.returncode == 0 and bool(resultado.stdout.strip())
            self._caps = dados
        return dict(self._caps)

    def argv(self, workspace, session_id=None, prompt=None) -> tuple[str, ...]:
        """Monta argv verificando cada flag contra o help da CLI instalada."""
        alvo = _validar_workspace(workspace)
        caps = self.capabilities()
        if not caps["disponivel"]:
            raise SecurityError("OpenCode indisponível ou --help falhou")
        if "directory" not in caps["argumentos"]:
            raise SecurityError("argumento <directory> não verificado no --help")
        partes = [self.cmd, str(alvo)]
        if session_id:
            if not isinstance(session_id, str) or not _ID_SESSAO.fullmatch(session_id):
                raise SecurityError("ID de sessão inválido")
            if "--session" not in caps["flags"]:
                raise SecurityError("flag --session não verificada no --help")
            partes.extend(["--session", session_id])
        if prompt:
            if not isinstance(prompt, str) or "\x00" in prompt:
                raise SecurityError("prompt inválido")
            if "--prompt" not in caps["flags"]:
                raise SecurityError("flag --prompt não verificada no --help")
            partes.extend(["--prompt", prompt])
        return build_argv(partes[0], partes[1:])

    def sessao_id_de(self, argv) -> str | None:
        """Extrai ID apenas se veio da listagem oficial e da flag documentada."""
        args = tuple(argv)
        caps = self.capabilities()
        if "--session" not in caps["flags"]:
            return None
        valor: str | None = None
        for indice, item in enumerate(args):
            if item == "--session" and indice + 1 < len(args):
                valor = args[indice + 1]
            elif (item == "-s" and caps["aliases"].get("-s") == "--session"
                  and indice + 1 < len(args)):
                valor = args[indice + 1]
            elif isinstance(item, str) and item.startswith("--session="):
                valor = item.split("=", 1)[1]
        if not valor or not _ID_SESSAO.fullmatch(valor):
            return None
        if valor not in self._ids_oficiais:
            self.ultimo_limite = "ID não consta na listagem oficial de sessões"
            return None
        return valor

    def listar_sessoes(self) -> list[dict]:
        """Usa ``opencode session list --format json`` quando verificado no help.

        Limite registrado em ``ultimo_limite``: se a CLI não declarar o
        subcomando ``session list`` com ``--format json``, nada é inventado e a
        lista é vazia. Nenhum ID é aceito sem vir dessa listagem oficial.
        """
        self.ultimo_limite = ""
        caps = self.capabilities()
        if not caps["disponivel"] or "session" not in caps["subcomandos"]:
            self.ultimo_limite = "subcomando oficial 'session' não verificado no --help"
            return []
        ajuda = self._run(["session", "--help"])
        sub = _parse_help(ajuda.stdout)
        if "list" not in sub["subcomandos"]:
            self.ultimo_limite = "subcomando 'session list' não verificado no help"
            return []
        ajuda_lista = self._run(["session", "list", "--help"])
        detalhes = _parse_help(ajuda_lista.stdout)
        if "--format" not in detalhes["flags"] or "json" not in ajuda_lista.stdout.lower():
            self.ultimo_limite = "formato json de 'session list' não verificado no help"
            return []
        resultado = self._run(["session", "list", "--format", "json"])
        if resultado.returncode != 0:
            self.ultimo_limite = "a listagem oficial falhou; nenhum ID aceito"
            return []
        try:
            dados = json.loads(resultado.stdout)
        except (TypeError, ValueError):
            self.ultimo_limite = "saída JSON da listagem oficial ilegível"
            return []
        sessoes: list[dict] = []
        if isinstance(dados, list):
            for item in dados:
                if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]:
                    sessoes.append(item)
                    self._ids_oficiais.add(item["id"])
        return sessoes
