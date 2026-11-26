# -*- coding: utf-8 -*-
"""Checkpoint atômico e locks de projeto com recuperação de lock órfão."""
from __future__ import annotations

import json
import os
from pathlib import Path
import time
from typing import Any

__all__ = ["FileLock", "atomic_write_json"]

_STALE_SECONDS = 300


def atomic_write_json(caminho: os.PathLike[str] | str, dados: Any) -> Path:
    """Escreve JSON com temp file + fsync + replace atômico."""
    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_name(destino.name + ".tmp")
    try:
        with temporario.open("w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, ensure_ascii=False, indent=2)
            arquivo.write("\n")
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, destino)
    finally:
        if temporario.exists():
            temporario.unlink()
    return destino


def _processo_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except (OSError, ValueError):
        return False
    return True


class FileLock:
    """Lock cooperativo por arquivo.

    Um escritor por projeto. Se o PID morreu ou o lock é antigo, o lock é
    considerado órfão e recuperado antes de tentar novamente.
    """

    def __init__(self, caminho: os.PathLike[str] | str, *, stale: int = _STALE_SECONDS):
        self.caminho = Path(caminho)
        self.stale = stale
        self._possui = False

    @property
    def possui(self) -> bool:
        return self._possui

    def acquire(self, timeout: float = 0.0) -> bool:
        if self._possui:
            return True
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        prazo = time.monotonic() + max(0.0, timeout)
        while True:
            try:
                fd = os.open(str(self.caminho), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                self._recuperar_se_orfao()
                if time.monotonic() >= prazo:
                    return False
                time.sleep(0.05)
                continue
            with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
                json.dump({"pid": os.getpid(), "criado": time.time()}, arquivo)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            self._possui = True
            return True

    def _recuperar_se_orfao(self) -> None:
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
            pid = int(dados.get("pid", -1))
            criado = float(dados.get("criado", 0.0))
        except (OSError, ValueError, TypeError):
            pid, criado = -1, 0.0
        if not _processo_vivo(pid) or (time.time() - criado) > self.stale:
            try:
                self.caminho.unlink(missing_ok=True)
            except OSError:
                pass

    def release(self) -> None:
        if not self._possui:
            return
        try:
            self.caminho.unlink(missing_ok=True)
        finally:
            self._possui = False
