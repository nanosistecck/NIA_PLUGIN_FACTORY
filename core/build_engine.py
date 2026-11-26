# -*- coding: utf-8 -*-
"""Construção e inspeção do formato real ``.niateck``.

O pacote é um ZIP com ``manifest.json`` (api=1, semver, id, nome, licença,
adaptador e hashes SHA-256) e ``upstream.json`` (origem, repositório, revisão).
A inspeção é somente leitura e rejeita travessia, colisão, symlink, bomba,
assinatura sem verificador e limites de 32 MiB / 200 arquivos / 64 MiB.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import zipfile

from core.models import validar_id
from core.security import redact

__all__ = ["BuildEngine", "BuildError"]

LIMITE_BYTES = 32 * 1024 * 1024
LIMITE_ARQUIVOS = 200
LIMITE_EXPANSAO = 64 * 1024 * 1024
RESERVADOS = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_CREDENCIAL_URL = re.compile(r"https?://[^/\s]+:[^/\s]+@")
_CONTRATOS = ("manifest.json", "upstream.json")


class BuildError(ValueError):
    """Pacote recusado pela política de construção/validação."""


def _seguro(nome: object) -> str:
    return str(nome).replace("\\", "/").strip("/")


def _validar_nome(nome: object, motivos: list[str]) -> str | None:
    """Valida um nome de entrada do ZIP espelhando o inspetor da NIA."""
    texto = str(nome)
    if not texto or texto.startswith("/") or re.match(r"^[A-Za-z]:", texto):
        motivos.append("caminho absoluto ou inválido no ZIP: " + texto)
        return None
    normalizado = _seguro(texto)
    partes = normalizado.split("/")
    if any(parte == ".." for parte in partes):
        motivos.append("travessia de diretório (..) no ZIP: " + texto)
        return None
    for parte in partes:
        if not parte or parte.endswith(".") or parte.endswith(" "):
            motivos.append("nome de arquivo inválido no Windows: " + texto)
            return None
        if parte.split(".", 1)[0].upper() in RESERVADOS:
            motivos.append("nome reservado do Windows no ZIP: " + texto)
            return None
    return normalizado


def _validar_manifesto(dados: dict, entradas: set[str], zf, motivos: list[str]) -> None:
    if type(dados.get("api")) is not int or dados.get("api") != 1:
        motivos.append("API do manifesto incompatível.")
    versao = dados.get("versao")
    if not isinstance(versao, str) or not _SEMVER.fullmatch(versao):
        motivos.append("Versão do manifesto inválida.")
    identificador = dados.get("id")
    if not isinstance(identificador, str) or not validar_id(identificador):
        motivos.append("Identificador do manifesto inválido.")
    nome = dados.get("nome")
    if not isinstance(nome, str) or not nome.strip():
        motivos.append("Nome do manifesto ausente.")
    licenca = dados.get("licenca")
    if not isinstance(licenca, str) or not licenca.strip():
        motivos.append("Licença do manifesto ausente.")
    adaptador = dados.get("adaptador")
    if not isinstance(adaptador, str) or _seguro(adaptador) not in entradas:
        motivos.append("Adaptador declarado não está no pacote.")
    hashes = dados.get("hashes")
    if not isinstance(hashes, dict):
        motivos.append("Hashes devem ser um objeto.")
    else:
        for caminho, esperado in hashes.items():
            alvo = _seguro(caminho)
            if alvo not in entradas:
                motivos.append("Arquivo do hash ausente: " + alvo)
                continue
            if not isinstance(esperado, str) or not _SHA256.fullmatch(esperado):
                motivos.append("Hash inválido no manifesto: " + alvo)
                continue
            try:
                encontrado = hashlib.sha256(zf.read(alvo)).hexdigest()
            except (KeyError, OSError):
                motivos.append("Arquivo do hash ausente: " + alvo)
                continue
            if encontrado != esperado:
                motivos.append("Hash não confere: " + alvo)
    if dados.get("assinatura"):
        motivos.append("Assinatura presente sem verificador disponível: pendente.")


def _validar_upstream(dados: object, motivos: list[str]) -> None:
    if not isinstance(dados, dict):
        motivos.append("upstream.json inválido.")
        return
    for chave in ("origem", "repositorio", "revisao"):
        valor = dados.get(chave)
        if not isinstance(valor, str) or not valor.strip():
            motivos.append("upstream.json incompleto: " + chave)
    for valor in dados.values():
        if isinstance(valor, str) and _CREDENCIAL_URL.search(valor):
            motivos.append("URL com credencial no upstream.json.")


def _normalizar_relatorio(resultado: object) -> dict:
    if isinstance(resultado, dict):
        dados = resultado
    else:
        dados = {
            "ok": getattr(resultado, "ok", False),
            "motivos": getattr(resultado, "motivos", ()),
            "manifest": getattr(resultado, "manifest", {}),
            "upstream": getattr(resultado, "upstream", {}),
            "entradas": getattr(resultado, "entradas", ()),
        }
    return {
        "ok": bool(dados.get("ok", False)),
        "motivos": list(dados.get("motivos") or ()),
        "manifest": dados.get("manifest") if isinstance(dados.get("manifest"), dict) else {},
        "upstream": dados.get("upstream") if isinstance(dados.get("upstream"), dict) else {},
        "entradas": tuple(dados.get("entradas") or ()),
    }


class BuildEngine:
    """Constrói, valida, hasheia e exporta pacotes ``.niateck``."""

    def __init__(self, db, settings, validator=None):
        self.db = db
        self.settings = settings
        self.validator = validator

    @staticmethod
    def _escrever_zip(arquivos: dict[str, bytes], manifest: dict, upstream: dict) -> bytes:
        """ZIP determinístico: ordem estável e metadados fixos."""
        conteudos = dict(arquivos)
        conteudos["manifest.json"] = (
            json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode("utf-8")
        conteudos["upstream.json"] = (
            json.dumps(upstream, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode("utf-8")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for nome in sorted(conteudos):
                info = zipfile.ZipInfo(nome, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o644 << 16
                zf.writestr(info, conteudos[nome])
        return buffer.getvalue()

    def construir(self, project_id: str, versao: str, licenca: str, adaptador: str,
                  arquivos: dict[str, bytes]) -> dict:
        """Gera o pacote, valida-o e registra o build no banco da Factory."""
        if not validar_id(project_id):
            raise BuildError(f"identificador de projeto inválido: {project_id!r}")
        if not isinstance(versao, str) or not _SEMVER.fullmatch(versao):
            raise BuildError("versão deve seguir SemVer (X.Y.Z)")
        if not isinstance(licenca, str) or not licenca.strip():
            raise BuildError("licença ausente")
        if not isinstance(arquivos, dict) or not arquivos:
            raise BuildError("arquivos devem ser um mapa não vazio")

        motivos: list[str] = []
        conteudos: dict[str, bytes] = {}
        for nome, dados in arquivos.items():
            normalizado = _validar_nome(nome, motivos)
            if normalizado is None:
                continue
            if normalizado in _CONTRATOS:
                motivos.append("nome reservado do pacote: " + normalizado)
                continue
            chave = normalizado.casefold()
            if chave in {c.casefold() for c in conteudos}:
                motivos.append("colisão de caminhos no Windows: " + normalizado)
                continue
            if isinstance(dados, (bytearray, memoryview)):
                dados = bytes(dados)
            if not isinstance(dados, bytes):
                motivos.append("conteúdo de arquivo inválido: " + normalizado)
                continue
            conteudos[normalizado] = dados
        adaptador_seguro = _validar_nome(adaptador, motivos)
        if adaptador_seguro is not None and adaptador_seguro not in conteudos:
            motivos.append("Adaptador declarado não está no pacote.")
        if len(conteudos) + len(_CONTRATOS) > LIMITE_ARQUIVOS:
            motivos.append("quantidade de entradas acima do limite.")
        if sum(len(dados) for dados in conteudos.values()) > LIMITE_EXPANSAO:
            motivos.append("expansão total acima do limite (ZIP bomb).")
        if motivos:
            raise BuildError("; ".join(redact(m) for m in motivos))

        hashes = {
            nome: hashlib.sha256(dados).hexdigest() for nome, dados in sorted(conteudos.items())
        }
        resumo = hashlib.sha256()
        for nome in sorted(conteudos):
            resumo.update(nome.encode("utf-8") + b"\x00" + conteudos[nome] + b"\x00")
        conteudo_sha = resumo.hexdigest()

        projeto = self.db.get("projects", project_id) or {}
        manifest = {
            "api": 1,
            "id": project_id,
            "versao": versao,
            "nome": str(projeto.get("name") or project_id),
            "licenca": licenca.strip(),
            "adaptador": adaptador_seguro,
            "hashes": hashes,
        }
        repositorio = str(projeto.get("repository") or project_id)
        upstream = {
            "origem": "importacao",
            "repositorio": repositorio,
            "revisao": str(projeto.get("revision") or "desconhecida"),
        }
        pacote = self._escrever_zip(conteudos, manifest, upstream)
        if len(pacote) > LIMITE_BYTES:
            raise BuildError("pacote acima do limite de 32 MiB")

        build_id = f"b_{project_id}_{versao.replace('.', '_')}_{conteudo_sha[:8]}"[:64]
        if not validar_id(build_id):
            raise BuildError("identificador de build gerado é inválido")
        self.settings.builds_dir.mkdir(parents=True, exist_ok=True)
        caminho = self.settings.builds_dir / f"{build_id}.niateck"
        sha256 = hashlib.sha256(pacote).hexdigest()
        if caminho.is_file():
            if self.hash(caminho) != sha256:
                raise BuildError("artefato existente com conteúdo diferente; não sobrescrever")
        else:
            temporario = caminho.with_name(caminho.name + ".tmp")
            with temporario.open("wb") as arquivo:
                arquivo.write(pacote)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            os.replace(temporario, caminho)

        relatorio = self.validar(caminho)
        if not relatorio["ok"]:
            if not self.db.get("builds", build_id):
                caminho.unlink(missing_ok=True)
            raise BuildError("pacote gerado reprovado: " + "; ".join(relatorio["motivos"]))

        existente = self.db.get("builds", build_id)
        if existente is None:
            self.db.insert("builds", {
                "id": build_id,
                "plugin_id": project_id,
                "version": versao,
                "sha256": sha256,
                "status": "validado",
                "tamanho": len(pacote),
                "schema_version": 1,
            })
            existente = self.db.get("builds", build_id) or {}
        return {
            "id": build_id,
            "plugin_id": project_id,
            "version": versao,
            "sha256": sha256,
            "tamanho": len(pacote),
            "status": existente.get("status") or "validado",
            "caminho": str(caminho),
            "ok": True,
            "manifest": manifest,
            "upstream": upstream,
        }

    def validar(self, caminho) -> dict:
        """Inspeciona o ZIP sem extrair, importar ou executar nada."""
        if self.validator is not None and hasattr(self.validator, "validar"):
            return _normalizar_relatorio(self.validator.validar(caminho))

        alvo = Path(caminho)
        if not alvo.is_file() or alvo.stat().st_size > LIMITE_BYTES:
            return {"ok": False, "motivos": ["arquivo ausente ou acima do limite de tamanho"],
                    "manifest": {}, "upstream": {}, "entradas": ()}
        motivos: list[str] = []
        manifest: dict = {}
        upstream: dict = {}
        nomes: list[str] = []
        try:
            with zipfile.ZipFile(alvo) as zf:
                entradas = zf.infolist()
                if len(entradas) > LIMITE_ARQUIVOS:
                    motivos.append("quantidade de entradas acima do limite.")
                normalizados: set[str] = set()
                visiveis: set[str] = set()
                total = 0
                for info in entradas:
                    nome = _validar_nome(info.filename, motivos)
                    if nome is None:
                        continue
                    chave = nome.casefold()
                    if chave in visiveis:
                        motivos.append("colisão de caminhos no Windows: " + nome)
                    visiveis.add(chave)
                    normalizados.add(nome)
                    nomes.append(nome)
                    total += info.file_size
                if total > LIMITE_EXPANSAO:
                    motivos.append("expansão total acima do limite (ZIP bomb).")
                for info in entradas:
                    if stat.S_ISLNK(info.external_attr >> 16):
                        motivos.append("symlink não é permitido no pacote.")
                if not {"manifest.json", "upstream.json"} <= normalizados:
                    motivos.append("manifest.json ou upstream.json ausente.")
                    return {"ok": False, "motivos": motivos, "manifest": {},
                            "upstream": {}, "entradas": tuple(nomes)}
                try:
                    carregado = json.loads(zf.read("manifest.json"))
                    upstream_carregado = json.loads(zf.read("upstream.json"))
                except (ValueError, KeyError, UnicodeDecodeError):
                    motivos.append("JSON do manifesto/upstream inválido.")
                    return {"ok": False, "motivos": motivos, "manifest": {},
                            "upstream": {}, "entradas": tuple(nomes)}
                if isinstance(carregado, dict):
                    manifest = carregado
                    _validar_manifesto(manifest, normalizados, zf, motivos)
                else:
                    motivos.append("Manifesto deve ser um objeto.")
                _validar_upstream(upstream_carregado, motivos)
                if isinstance(upstream_carregado, dict):
                    upstream = upstream_carregado
        except (zipfile.BadZipFile, OSError):
            return {"ok": False, "motivos": ["ZIP inválido ou corrompido"],
                    "manifest": {}, "upstream": {}, "entradas": ()}
        return {
            "ok": not bool(motivos),
            "motivos": motivos,
            "manifest": manifest,
            "upstream": upstream,
            "entradas": tuple(nomes),
        }

    def hash(self, caminho) -> str:
        """SHA-256 do arquivo, em blocos."""
        alvo = Path(caminho)
        if not alvo.is_file():
            raise BuildError("arquivo inexistente para hash")
        digest = hashlib.sha256()
        with alvo.open("rb") as arquivo:
            for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
                digest.update(bloco)
        return digest.hexdigest()

    def exportar(self, build_id: str, destino) -> Path:
        """Copia o artefato validado para ``destino`` sem tocá-lo na origem."""
        build = self.db.get("builds", build_id)
        if build is None:
            raise BuildError("build inexistente")
        origem = self.settings.builds_dir / f"{build_id}.niateck"
        if not origem.is_file():
            raise BuildError("artefato do build ausente")
        alvo = Path(destino)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origem, alvo)
        if self.hash(alvo) != build["sha256"]:
            raise BuildError("hash do artefato exportado não confere")
        return alvo
