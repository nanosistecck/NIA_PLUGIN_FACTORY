# -*- coding: utf-8 -*-
"""Importação e manutenção de repositórios em staging.

Nenhuma operação executa hooks ou submódulos: o único meio de obter código é o
adaptador Git injetado (duck typing, ``None`` = falha fechada). A revisão de
origem é imutável; ``fetch`` atualiza apenas ``ultima_revisao``.
"""
from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import re
import shutil
from typing import Any
from urllib.parse import urlparse

from core.models import Repository, validar_id
from core.paths import staging_para, validar_caminho_local
from core.security import SecurityError, ensure_within, redact, safe_url

__all__ = ["RepositoryManager"]

_LIMITE_ARQUIVOS = 200
_LIMITE_POR_ARQUIVO = 32 * 1024 * 1024
_LIMITE_TOTAL = 64 * 1024 * 1024
_IGNORADOS = frozenset({".git", ".hg", ".svn"})
_SHA = re.compile(r"^[0-9a-f]{7,64}$")


def _slug(valor: Any) -> str:
    texto = re.sub(r"[^a-z0-9]+", "_", str(valor or "").lower()).strip("_")[:64].strip("_")
    if not texto:
        return "repo"
    if not texto[0].isalpha():
        texto = "r_" + texto
    return texto[:64].rstrip("_") or "repo"


def _id_ou_erro(identificador: Any) -> str:
    if not isinstance(identificador, str) or not validar_id(identificador):
        raise ValueError("identificador inválido")
    return identificador


def _partes_seguras(caminho: Path) -> None:
    """Recusa links/reparse points em qualquer componente do caminho."""
    atual = Path(caminho.parts[0]) if caminho.parts else caminho
    for parte in caminho.parts[1:]:
        atual = atual / parte
        try:
            informacoes = os.lstat(atual)
        except OSError:
            continue
        atributos = getattr(informacoes, "st_file_attributes", 0)
        if os.path.islink(atual) or atributos & 0x00000400:
            raise SecurityError("reparse point não permitido no repositório")


def _revisao_local(caminho: Path) -> tuple[str, int]:
    """Hash determinístico do conteúdo útil, com cotas e sem seguir links."""
    resumo = sha256()
    total = 0
    quantidade = 0
    for diretorio, subdiretorios, arquivos in os.walk(caminho, followlinks=False):
        subdiretorios[:] = [d for d in subdiretorios if d not in _IGNORADOS]
        _partes_seguras(Path(diretorio))
        for nome in sorted(arquivos):
            arquivo = Path(diretorio) / nome
            if os.path.islink(arquivo):
                raise SecurityError("link simbólico não permitido no repositório")
            tamanho = arquivo.stat().st_size
            if tamanho > _LIMITE_POR_ARQUIVO:
                raise SecurityError("arquivo excede a quota permitida")
            total += tamanho
            quantidade += 1
            if quantidade > _LIMITE_ARQUIVOS or total > _LIMITE_TOTAL:
                raise SecurityError("repositório excede a quota permitida")
            resumo.update(arquivo.relative_to(caminho).as_posix().encode("utf-8"))
            resumo.update(b"\x00")
            with arquivo.open("rb") as dados:
                while bloco := dados.read(1024 * 1024):
                    resumo.update(bloco)
    return resumo.hexdigest(), total


class RepositoryManager:
    """Domínio de repositórios; ``git`` é um adaptador injetado opcional."""

    def __init__(self, db: Any, settings: Any, git: Any = None):
        self.db = db
        self.settings = settings
        self.git = git

    # ------------------------------------------------------------------
    # auxiliares
    # ------------------------------------------------------------------

    def _novo_id(self, base: str) -> str:
        candidato = base
        indice = 2
        while self.db.get("repositories", candidato) is not None:
            sufixo = f"_{indice}"
            candidato = base[:64 - len(sufixo)] + sufixo
            indice += 1
        return candidato

    def _destino(self, identificador: str) -> Path:
        return staging_para(self.settings, identificador)

    def _revisao_de(self, destino: Path) -> str:
        if self.git is not None and hasattr(self.git, "rev_parse"):
            try:
                obtida = self.git.rev_parse(destino, "HEAD")
            except Exception as exc:
                raise RuntimeError(f"falha ao fixar revisão: {redact(str(exc))}") from None
            if isinstance(obtida, str) and _SHA.fullmatch(obtida):
                return obtida
        revisao, _ = _revisao_local(destino)
        return revisao

    def _copiar(self, origem: Path, destino: Path) -> None:
        seguro = ensure_within(self.settings.root, destino)
        if seguro.is_symlink():
            raise SecurityError("destino de staging inválido")
        if seguro.exists():
            shutil.rmtree(seguro)
        seguro.mkdir(parents=True, exist_ok=True)
        for diretorio, subdiretorios, arquivos in os.walk(origem, followlinks=False):
            subdiretorios[:] = [d for d in subdiretorios if d not in _IGNORADOS]
            relativo = Path(diretorio).relative_to(origem)
            alvo = seguro / relativo
            alvo.mkdir(parents=True, exist_ok=True)
            for nome in sorted(arquivos):
                fonte = Path(diretorio) / nome
                if os.path.islink(fonte):
                    raise SecurityError("link simbólico não permitido no repositório")
                shutil.copyfile(fonte, alvo / nome)

    def _registrar(self, identificador: str, origem: str, revisao: str,
                   tamanho: int) -> dict[str, Any]:
        modelo = Repository(id=identificador, origem=origem, revisao=revisao,
                            state="imported", tamanho=tamanho)
        self.db.insert("repositories", {
            "id": modelo.id,
            "origem": modelo.origem,
            "revisao": modelo.revisao,
            "ultima_revisao": modelo.revisao,
            "tamanho": modelo.tamanho,
            "state": modelo.state,
        })
        return self.db.get("repositories", identificador)

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def importar_local(self, caminho: os.PathLike[str] | str) -> dict[str, Any]:
        origem = validar_caminho_local(caminho, permitir_fora=True)
        if not origem.is_dir():
            raise ValueError("origem local não é um diretório")
        revisao, tamanho = _revisao_local(origem)

        anterior = self.db.query(
            "SELECT * FROM repositories WHERE origem = ? AND revisao = ?",
            (str(origem), revisao))
        if anterior and self._destino(anterior[0]["id"]).is_dir():
            return anterior[0]

        identificador = self._novo_id(_slug(origem.name))
        self._copiar(origem, self._destino(identificador))
        return self._registrar(identificador, str(origem), revisao, tamanho)

    def importar_url(self, url: str) -> dict[str, Any]:
        segura = safe_url(url)
        if self.git is None:
            raise RuntimeError("adaptador git ausente")

        anterior = self.db.query("SELECT * FROM repositories WHERE origem = ?", (segura,))
        if anterior and self._destino(anterior[0]["id"]).is_dir():
            return anterior[0]

        identificador = self._novo_id(_slug(Path(urlparse(segura).path).name))
        destino = self._destino(identificador)
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            # Nunca solicitar submódulos nem hooks ao adaptador.
            self.git.clone(segura, destino)
        except Exception as exc:
            raise RuntimeError(f"falha no clone: {redact(str(exc))}") from None
        revisao = self._revisao_de(destino)
        tamanho = sum(p.stat().st_size for p in destino.rglob("*") if p.is_file())
        return self._registrar(identificador, segura, revisao, tamanho)

    def fetch(self, repo_id: str) -> dict[str, Any]:
        identificador = _id_ou_erro(repo_id)
        registro = self.db.get("repositories", identificador)
        if registro is None:
            raise ValueError("repositório inexistente")
        if self.git is None:
            raise RuntimeError("adaptador git ausente")
        destino = self._destino(identificador)
        if not destino.is_dir():
            raise ValueError("staging do repositório ausente")
        try:
            self.git.fetch(destino)
        except Exception as exc:
            raise RuntimeError(f"falha no fetch: {redact(str(exc))}") from None
        self.db.update("repositories", identificador,
                       {"ultima_revisao": self._revisao_de(destino)})
        return self.db.get("repositories", identificador)

    def listar(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT * FROM repositories ORDER BY created_at, id")

    def comparar(self, repo_id: str) -> dict[str, Any]:
        identificador = _id_ou_erro(repo_id)
        registro = self.db.get("repositories", identificador)
        if registro is None:
            raise ValueError("repositório inexistente")
        return {
            "id": identificador,
            "revisao": registro["revisao"],
            "ultima_revisao": registro["ultima_revisao"],
            "alterado": bool(registro["ultima_revisao"]
                             and registro["ultima_revisao"] != registro["revisao"]),
        }

    def limpar_nao_utilizados(self) -> int:
        usados = {linha["repository"] for linha in
                  self.db.query("SELECT DISTINCT repository FROM projects")}
        candidatos = self.db.query("SELECT id FROM repositories")
        removidos = 0
        with self.db.transaction() as conn:
            for linha in candidatos:
                identificador = linha["id"]
                if identificador in usados:
                    continue
                cur = conn.execute("DELETE FROM repositories WHERE id = ?", (identificador,))
                if cur.rowcount == 0:
                    continue
                removidos += 1
                pai = self._destino(identificador).parent
                seguro = ensure_within(self.settings.root, pai)
                if seguro.is_dir() and not seguro.is_symlink():
                    shutil.rmtree(seguro, ignore_errors=True)
        return removidos
