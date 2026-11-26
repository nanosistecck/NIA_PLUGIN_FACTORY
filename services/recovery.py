# -*- coding: utf-8 -*-
"""Recuperação e reconciliação do estado operacional da Factory.

Nenhuma verificação executa código externo. A checagem de PID evita
``os.kill(pid, 0)`` no Windows (onde isso terminaria o processo): usa-se
psutil ou ``OpenProcess``/``GetExitCodeProcess`` somente em leitura.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import sqlite3
import time
from typing import Any, Callable

__all__ = ["Recovery"]

_PADRAO_STALE = 300


def _processo_vivo(pid: int) -> bool:
    """Verifica existência sem sinal de término (seguro no Windows)."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import psutil  # type: ignore
            return bool(psutil.pid_exists(pid))
        except Exception:
            pass
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return False
            try:
                codigo = ctypes.c_ulong()
                if not kernel32.GetExitCodeProcess(handle, ctypes.byref(codigo)):
                    return False
                return codigo.value == STILL_ACTIVE
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return False
    try:
        os.kill(pid, 0)  # POSIX: sinal 0 apenas consulta
    except (OSError, ValueError):
        return False
    return True


def _inicio_processo(pid: int) -> float | None:
    """Timestamp de início do processo (para detectar reuso de PID)."""
    try:
        import psutil  # type: ignore
        return float(psutil.Process(int(pid)).create_time())
    except Exception:
        return None


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _parse_data(valor: Any) -> datetime | None:
    if not isinstance(valor, str) or not valor.strip():
        return None
    texto = valor.strip().replace("Z", "+00:00")
    try:
        dado = datetime.fromisoformat(texto)
    except ValueError:
        return None
    if dado.tzinfo is None:
        dado = dado.replace(tzinfo=timezone.utc)
    return dado


class Recovery:
    """Verifica integridade e recupera estados órfãos/obsoletos."""

    def __init__(self, db, settings, *, agora: Callable[[], datetime] | None = None,
                 inicio_processo: Callable[[int], float | None] | None = None,
                 processo_vivo: Callable[[int], bool] | None = None,
                 stale_segundos: int = _PADRAO_STALE):
        self.db = db
        self.settings = settings
        self._agora = agora or _agora
        self._inicio_processo = inicio_processo or _inicio_processo
        self._processo_vivo = processo_vivo or _processo_vivo
        self.stale_segundos = int(stale_segundos)

    # ---------- identidade / tempo ----------

    def _identidade_atual(self) -> str:
        inicio = self._inicio_processo(os.getpid())
        sufixo = f":{int(inicio)}" if inicio is not None else ""
        return f"{os.getpid()}:{socket.gethostname()}{sufixo}"

    # ---------- integridade ----------

    def verificar_integridade(self) -> dict:
        """Relatório de PRAGMA quick_check, FKs e versão do esquema."""
        problemas: list[str] = []
        caminho = Path(self.db.path)
        tamanho = caminho.stat().st_size if caminho.is_file() else 0
        quick = "indisponível"
        try:
            linhas = self.db.query("PRAGMA quick_check")
            valores = [next(iter(linha.values())) for linha in linhas]
            quick = ", ".join(str(valor) for valor in valores) or "vazio"
            if quick.lower() != "ok":
                problemas.append("quick_check: " + quick)
        except sqlite3.DatabaseError as exc:
            problemas.append("quick_check falhou: " + type(exc).__name__)
        try:
            fk = self.db.query("PRAGMA foreign_key_check")
        except sqlite3.DatabaseError:
            fk = []
        if fk:
            problemas.append(f"{len(fk)} violação(ões) de foreign key")
        try:
            versao = self.db.user_version
        except sqlite3.DatabaseError:
            versao = -1
        if versao not in (1, 2):
            problemas.append("versão de esquema inesperada: " + str(versao))
        return {
            "ok": not problemas,
            "problemas": problemas,
            "quick_check": quick,
            "foreign_keys": fk,
            "user_version": versao,
            "tamanho_bytes": tamanho,
            "caminho": str(caminho),
        }

    # ---------- locks ----------

    def _diretorios_locks(self) -> list[Path]:
        raiz = Path(self.settings.root)
        return [raiz / "state", Path(self.settings.data_dir),
                Path(self.settings.data_dir) / "locks"]

    def _locks_orfos(self) -> list[Path]:
        orfaos: list[Path] = []
        identidade = self._identidade_atual()
        agora = time.time()
        vistos: set[Path] = set()
        for diretorio in self._diretorios_locks():
            if not diretorio.is_dir():
                continue
            for caminho in sorted(diretorio.glob("*.lock")):
                if caminho in vistos:
                    continue
                vistos.add(caminho)
                try:
                    dados = json.loads(caminho.read_text(encoding="utf-8"))
                except (OSError, ValueError, TypeError):
                    dados = {}
                pid = dados.get("pid", -1) if isinstance(dados, dict) else -1
                criado = dados.get("criado", 0.0) if isinstance(dados, dict) else 0.0
                ident = dados.get("identidade") if isinstance(dados, dict) else None
                try:
                    pid = int(pid)
                except (TypeError, ValueError):
                    pid = -1
                try:
                    criado = float(criado)
                except (TypeError, ValueError):
                    criado = 0.0
                identidade_diferente = (
                    isinstance(ident, str) and bool(ident) and ident != identidade)
                if (not self._processo_vivo(pid)
                        or (agora - criado) > self.stale_segundos
                        or identidade_diferente):
                    orfaos.append(caminho)
        return orfaos

    def recuperar_locks(self) -> int:
        """Remove locks órfãos (PID morto, antigo ou de outra identidade)."""
        removidos = 0
        for caminho in self._locks_orfos():
            try:
                caminho.unlink()
                removidos += 1
            except OSError:
                pass
        return removidos

    # ---------- PID / sessões ----------

    def _sessoes_obsoletas(self) -> list[dict]:
        agora = self._agora()
        obsoletas: list[dict] = []
        sql = ("SELECT id, pid, state, started_at, updated_at "
               "FROM sessions WHERE pid IS NOT NULL")
        for sessao in self.db.query(sql):
            try:
                pid = int(sessao["pid"])
            except (TypeError, ValueError):
                pid = 0
            if pid <= 0:
                obsoletas.append(sessao)
                continue
            vivo = self._processo_vivo(pid)
            inicio = self._inicio_processo(pid)
            criado = _parse_data(sessao.get("started_at"))
            atualizado = _parse_data(sessao.get("updated_at"))
            reutilizado = bool(
                vivo and inicio is not None and criado is not None
                and criado.timestamp() < inicio - 2.0
            )
            inativo = bool(
                atualizado is not None
                and (agora - atualizado).total_seconds() > self.stale_segundos
            )
            if not vivo or reutilizado or (inativo and sessao["state"] == "iniciada"):
                obsoletas.append(sessao)
        return obsoletas

    def reconciliar_pid(self) -> int:
        """Reconcilia sessões com PID morto, reutilizado ou inativo."""
        agora = self._agora().isoformat(timespec="seconds")
        total = 0
        for sessao in self._sessoes_obsoletas():
            if self.db.update("sessions", sessao["id"],
                              {"state": "encerrada", "updated_at": agora}):
                total += 1
        return total

    # ---------- eventos ----------

    def reconstruir_indice_eventos(self) -> int:
        """Ingere eventos de events.jsonl e recria o índice; idempotente."""
        caminho = Path(self.settings.data_dir) / "events.jsonl"
        inseridos = 0
        if caminho.is_file():
            for linha in caminho.read_text(encoding="utf-8").splitlines():
                if not linha.strip():
                    continue
                try:
                    dado = json.loads(linha)
                except ValueError:
                    continue
                if not isinstance(dado, dict):
                    continue
                event_id = str(dado.get("event_id") or "").strip()
                tipo = str(dado.get("type") or "").strip()
                if not event_id or not tipo:
                    continue
                payload = json.dumps(dado.get("payload", {}), ensure_ascii=False,
                                     sort_keys=True)
                if self.db.ingest_event(event_id, tipo, payload, dado.get("timestamp")):
                    inseridos += 1
        self.db.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp)")
        return inseridos

    # ---------- relatório ----------

    def relatorio(self) -> dict:
        """Consolida o estado sem alterar nada."""
        try:
            total_eventos = self.db.query(
                "SELECT COUNT(*) AS n FROM events")[0]["n"]
        except (sqlite3.Error, IndexError):
            total_eventos = 0
        return {
            "integridade": self.verificar_integridade(),
            "locks_orfos": len(self._locks_orfos()),
            "sessoes_obsoletas": len(self._sessoes_obsoletas()),
            "eventos": int(total_eventos),
            "gerado_em": self._agora().isoformat(timespec="seconds"),
        }
