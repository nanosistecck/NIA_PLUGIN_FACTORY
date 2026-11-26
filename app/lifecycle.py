# -*- coding: utf-8 -*-
"""Ciclo de vida: instância única, desligamento cooperativo e Lock de projeto."""
from __future__ import annotations

from contextlib import contextmanager
import signal
from typing import Iterator

from services.checkpoints import FileLock


class InstanciaUnica:
    """Impede duas Factories escrevendo o mesmo estado ao mesmo tempo."""

    def __init__(self, caminho):
        self._lock = FileLock(caminho)

    def adquirir(self) -> bool:
        return self._lock.acquire(timeout=0)

    def liberar(self) -> None:
        self._lock.release()

    @property
    def adquirida(self) -> bool:
        return self._lock.possui


@contextmanager
def sinais_cooperativos(ao_encerrar) -> Iterator[None]:
    """Conecta Ctrl+C/SIGTERM a uma chamada cooperativa (sem matar processos)."""
    anterior = {}

    def tratar(_sinal, _frame):
        ao_encerrar()

    for nome in ("SIGINT", "SIGTERM"):
        sinal_obj = getattr(signal, nome, None)
        if sinal_obj is None:
            continue
        try:
            anterior[sinal_obj] = signal.getsignal(sinal_obj)
            signal.signal(sinal_obj, tratar)
        except (ValueError, OSError):
            pass
    try:
        yield
    finally:
        for sinal_obj, handler in anterior.items():
            try:
                signal.signal(sinal_obj, handler)
            except (ValueError, OSError):
                pass


class Desligamento:
    """Coordena parada de workers e fechamento do banco."""

    def __init__(self):
        self._pedidos = 0
        self._parciais = []

    def registrar(self, funcao) -> None:
        self._parciais.append(funcao)

    def solicitar(self) -> None:
        self._pedidos += 1

    @property
    def solicitado(self) -> bool:
        return self._pedidos > 0

    def executar(self) -> None:
        for funcao in reversed(self._parciais):
            try:
                funcao()
            except Exception:
                pass
