# -*- coding: utf-8 -*-
"""Progresso operacional: eventos idempotentes, checkpoint atômico e watcher.

Eventos são ingeridos pelo banco (ID único). O checkpoint registra qual foi o
último evento visto; eventos posteriores tornam o progresso obsoleto até um
novo checkpoint. Nenhuma execução de código externa acontece aqui.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any, Callable

from core.models import Event, validar_id
from services.checkpoints import atomic_write_json

__all__ = ["AdaptadorWatcher", "ProgressEngine"]


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AdaptadorWatcher:
    """Watcher simples com debounce e relógio injetável.

    ``notificar`` registra a mudança; ``disparar`` só chama o callback depois
    que o intervalo de debounce tiver decorrido desde a última notificação.
    """

    def __init__(self, callback: Callable[[Any], None], debounce: float = 0.8,
                 relogio: Callable[[], float] | None = None):
        if not callable(callback):
            raise TypeError("callback deve ser chamável")
        self._callback = callback
        self._debounce = max(0.0, float(debounce))
        self._relogio = relogio or time.monotonic
        self._caminhos: list[Path] = []
        self._pendente: Path | None = None
        self._ultimo: float | None = None

    def registrar(self, caminho: Any) -> Path:
        alvo = Path(caminho)
        self._caminhos.append(alvo)
        return alvo

    @property
    def caminhos(self) -> tuple[Path, ...]:
        return tuple(self._caminhos)

    def notificar(self, caminho: Any = None) -> None:
        if caminho is None:
            candidato = self._caminhos[-1] if self._caminhos else None
        else:
            candidato = Path(caminho)
            if candidato not in self._caminhos:
                self._caminhos.append(candidato)
        self._pendente = candidato
        self._ultimo = float(self._relogio())

    def deve_disparar(self, agora: float | None = None) -> bool:
        if self._pendente is None or self._ultimo is None:
            return False
        instante = float(self._relogio() if agora is None else agora)
        return (instante - self._ultimo) >= self._debounce

    def disparar(self, agora: float | None = None) -> bool:
        if not self.deve_disparar(agora):
            return False
        caminho = self._pendente
        self._pendente = None
        self._ultimo = None
        self._callback(caminho)
        return True

    def parar(self) -> None:
        self._pendente = None
        self._ultimo = None
        self._caminhos.clear()


class ProgressEngine:
    """Registra eventos e mantém o checkpoint técnico de um projeto."""

    def __init__(self, db, settings, *, watcher_factory=None, debounce=None):
        self.db = db
        self.settings = settings
        self._watcher_factory = watcher_factory
        padrao = getattr(settings, "watcher_debounce", 0.8)
        self._debounce = float(padrao if debounce is None else debounce)

    def registrar_evento(self, event: Event) -> bool:
        """Injeta o evento uma única vez; devolve False se já existia."""
        event_id = getattr(event, "event_id", None)
        tipo = getattr(event, "type", None)
        if not event_id or not tipo:
            raise ValueError("evento sem event_id ou type")
        payload = getattr(event, "payload", {}) or {}
        try:
            texto = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
        except (TypeError, ValueError) as exc:
            raise ValueError("payload do evento não serializável") from exc
        timestamp = getattr(event, "timestamp", None)
        return self.db.ingest_event(str(event_id), str(tipo), texto, timestamp)

    def _eventos(self, project_id: str) -> list[dict[str, Any]]:
        eventos: list[dict[str, Any]] = []
        for linha in self.db.query(
                "SELECT event_id, type, payload, timestamp, ingested_at FROM events"):
            try:
                payload = json.loads(linha.get("payload") or "{}")
            except (TypeError, ValueError):
                payload = {}
            if not isinstance(payload, dict) or payload.get("project_id") != project_id:
                continue
            eventos.append({
                "event_id": linha["event_id"],
                "type": linha["type"],
                "payload": payload,
                "timestamp": linha.get("timestamp"),
                "ingested_at": linha.get("ingested_at") or "",
            })
        eventos.sort(key=lambda item: item["ingested_at"])
        return eventos

    def _caminho_checkpoint(self, project_id: str) -> Path:
        if not validar_id(project_id):
            raise ValueError(f"project_id inválido: {project_id!r}")
        return self.settings.root / "state" / "progress" / f"{project_id}.json"

    def _ler_checkpoint(self, project_id: str) -> dict[str, Any]:
        caminho = self._caminho_checkpoint(project_id)
        if not caminho.is_file():
            return {}
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return dados if isinstance(dados, dict) else {}

    def atualizar_checkpoint(self, project_id: str, dados: dict[str, Any]) -> Path:
        """Escreve o checkpoint via temp + replace, sem perder leituras."""
        conteudo = dict(dados or {})
        eventos = self._eventos(project_id)
        conteudo.update({
            "project_id": project_id,
            "atualizado_em": _agora(),
            "ultimo_evento_id": eventos[-1]["event_id"] if eventos else None,
            "obsoleto": bool(conteudo.get("obsoleto", False)),
        })
        conteudo.pop("motivo_obsoleto", None)
        return atomic_write_json(self._caminho_checkpoint(project_id), conteudo)

    def marcar_obsoleto(self, project_id: str) -> None:
        conteudo = self._ler_checkpoint(project_id)
        conteudo.update({
            "project_id": project_id,
            "obsoleto": True,
            "motivo_obsoleto": "checkpoint marcado explicitamente como obsoleto",
            "marcado_em": _agora(),
        })
        atomic_write_json(self._caminho_checkpoint(project_id), conteudo)

    def progresso(self, project_id: str) -> dict[str, Any]:
        """Resumo dos eventos e do checkpoint, com detecção de obsolescência."""
        eventos = self._eventos(project_id)
        checkpoint = self._ler_checkpoint(project_id)
        por_tipo: dict[str, int] = {}
        for evento in eventos:
            por_tipo[evento["type"]] = por_tipo.get(evento["type"], 0) + 1

        motivos: list[str] = []
        if checkpoint.get("obsoleto"):
            motivos.append(str(checkpoint.get("motivo_obsoleto") or "checkpoint obsoleto"))
        registrado = checkpoint.get("ultimo_evento_id")
        atual = eventos[-1]["event_id"] if eventos else None
        if registrado is not None and registrado != atual:
            motivos.append("novos eventos desde o último checkpoint")

        return {
            "project_id": project_id,
            "eventos": len(eventos),
            "por_tipo": por_tipo,
            "ultimo_evento": eventos[-1]["event_id"] if eventos else None,
            "checkpoint": checkpoint or None,
            "obsoleto": bool(motivos),
            "motivos": motivos,
        }

    def watcher_para(self, project_id: str, callback: Callable[[Any], None]):
        """Cria um watcher injetável com debounce; não inicia threads."""
        if self._watcher_factory is not None:
            return self._watcher_factory(callback=callback, debounce=self._debounce)
        watcher = AdaptadorWatcher(callback, self._debounce)
        candidato = self.settings.workspaces_dir / project_id
        if candidato.is_dir():
            watcher.registrar(candidato)
        return watcher
