# -*- coding: utf-8 -*-
"""Monitoramento operacional: watcher com debounce, métricas reais e logs.

Nenhum valor de CPU/RAM é inventado: sem ``psutil`` (ou em falha de leitura)
as métricas são ``None`` com motivo explícito. O watcher é injetável para
testes; o padrão usa ``QFileSystemWatcher`` do PyQt6 quando disponível.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading
import time

from core.security import redact

__all__ = ["Monitor"]

_AUTO = object()


def _obter_psutil():
    """Importa psutil sob demanda; devolve None quando indisponível."""
    try:
        import psutil  # type: ignore
    except Exception:
        return None
    return psutil


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class _QtWatcher:
    """Adaptador mínimo sobre QFileSystemWatcher (somente Qt local)."""

    def __init__(self, callback):
        from PyQt6.QtCore import QFileSystemWatcher  # importado sob demanda

        self._watcher = QFileSystemWatcher()
        self._watcher.fileChanged.connect(callback)

    def add(self, caminho: str) -> None:
        self._watcher.addPath(str(caminho))

    def remove(self, caminho: str) -> None:
        self._watcher.removePath(str(caminho))

    def stop(self) -> None:
        try:
            self._watcher.fileChanged.disconnect()
        except Exception:
            pass


class Monitor:
    """Observa caminhos com debounce e coleta métricas do processo real."""

    def __init__(self, db, settings, watcher_factory=None, *,
                 timer_factory=None, psutil_module=_AUTO):
        self.db = db
        self.settings = settings
        self._watcher_factory = watcher_factory or _QtWatcher
        self._timer_factory = timer_factory or threading.Timer
        self._psutil = psutil_module
        self._debounce = float(getattr(settings, "watcher_debounce", 0.8))
        self._callbacks: dict[str, object] = {}
        self._timers: dict[str, object] = {}
        self._watcher = None
        self._parado = False
        self._lock = threading.Lock()

    # ---------- watcher / debounce ----------

    def debounce(self, segundos: float = 0.8) -> float:
        """Define o intervalo de debounce em segundos (>= 0)."""
        valor = float(segundos)
        if valor < 0:
            raise ValueError("debounce não pode ser negativo")
        self._debounce = valor
        return valor

    def registrar(self, caminho, callback) -> bool:
        """Registra callback para um caminho; dispara após o debounce."""
        if self._parado:
            raise RuntimeError("Monitor já foi parado")
        if not callable(callback):
            raise TypeError("callback deve ser chamável")
        chave = str(caminho)
        with self._lock:
            if self._watcher is None:
                self._watcher = self._watcher_factory(self._ao_alterar)
            self._callbacks[chave] = callback
        adicionar = getattr(self._watcher, "add", None)
        if adicionar is None:
            adicionar = getattr(self._watcher, "addPath", None)
        if not callable(adicionar):
            raise TypeError("watcher não expõe add/addPath")
        adicionar(chave)
        return True

    def _ao_alterar(self, caminho) -> None:
        chave = str(caminho)
        with self._lock:
            if self._parado or chave not in self._callbacks:
                return
            anterior = self._timers.pop(chave, None)
            if anterior is not None:
                anterior.cancel()
            timer = self._timer_factory(self._debounce, self._disparar, (chave,))
            self._timers[chave] = timer
        timer.start()

    def _disparar(self, chave: str) -> None:
        with self._lock:
            self._timers.pop(chave, None)
            callback = self._callbacks.get(chave)
            if callback is None or self._parado:
                return
        callback(chave)

    def parar(self) -> None:
        """Cancela timers, remove inscrições e libera o watcher."""
        with self._lock:
            self._parado = True
            callbacks = dict(self._callbacks)
            timers = list(self._timers.values())
            self._callbacks.clear()
            self._timers.clear()
            watcher = self._watcher
            self._watcher = None
        for timer in timers:
            try:
                timer.cancel()
            except Exception:
                pass
        if watcher is not None:
            remover = getattr(watcher, "remove", None) or getattr(watcher, "removePath", None)
            if callable(remover):
                for chave in callbacks:
                    try:
                        remover(chave)
                    except Exception:
                        pass
            parar = getattr(watcher, "stop", None)
            if callable(parar):
                parar()

    # ---------- métricas ----------

    def coletar_metricas(self) -> dict:
        """CPU/RAM reais; ausência de psutil gera None + motivo (sem invenção)."""
        base = {
            "cpu_percent": None,
            "processo_cpu_percent": None,
            "ram_bytes": None,
            "ram_mb": None,
            "origem": None,
            "motivo": None,
            "pid": os.getpid(),
            "coletado_em": _agora(),
        }
        modulo = _obter_psutil() if self._psutil is _AUTO else self._psutil
        if modulo is None:
            base["motivo"] = "psutil indisponível: CPU/RAM não informados (sem estimativa)"
            return base
        try:
            cpu = float(modulo.cpu_percent(interval=0.0))
            processo = modulo.Process()
            rss = int(processo.memory_info().rss)
            cpu_processo = float(processo.cpu_percent(interval=0.0))
        except Exception as exc:
            base["motivo"] = "falha ao coletar métricas com psutil: " + type(exc).__name__
            return base
        base.update({
            "cpu_percent": cpu,
            "processo_cpu_percent": cpu_processo,
            "ram_bytes": rss,
            "ram_mb": round(rss / (1024 * 1024), 2),
            "origem": "psutil",
        })
        return base

    # ---------- logs ----------

    def logs_rotativos(self, *, max_bytes: int = 1024 * 1024,
                       backups: int = 3) -> Path:
        """Registra uma amostra em JSONL e rotaciona por tamanho."""
        pasta = Path(self.settings.logs_dir)
        pasta.mkdir(parents=True, exist_ok=True)
        atual = pasta / "factory.log"
        limites = max(1, int(max_bytes))
        quantidade = max(0, int(backups))
        if atual.is_file() and atual.stat().st_size >= limites:
            for indice in range(quantidade, 0, -1):
                origem = atual if indice == 1 else pasta / f"factory.{indice - 1}.log"
                destino = pasta / f"factory.{indice}.log"
                if not origem.exists():
                    continue
                if destino.exists():
                    destino.unlink()
                os.replace(origem, destino)
        registro = self.coletar_metricas()
        linha = redact(json.dumps(registro, ensure_ascii=False, sort_keys=True))
        with atual.open("a", encoding="utf-8") as arquivo:
            arquivo.write(linha + "\n")
        return atual
