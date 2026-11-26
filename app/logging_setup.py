# -*- coding: utf-8 -*-
"""Logs rotativos e sanitizados. Nenhum segredo é gravado."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from core.security import redact

_MAX_BYTES = 2 * 1024 * 1024
_COPIAS = 3


class _Redactor(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: redact(str(v)) for k, v in record.args.items()}
            else:
                record.args = tuple(redact(str(v)) for v in record.args)
        return True


def configurar_logs(diretorio: Path, *, nivel: int = logging.INFO) -> logging.Logger:
    diretorio.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("nia_factory")
    logger.setLevel(nivel)
    logger.propagate = False
    if any(isinstance(h, RotatingFileHandler) and
           getattr(h, "baseFilename", "").endswith("factory.log") for h in logger.handlers):
        return logger
    handler = RotatingFileHandler(
        diretorio / "factory.log", maxBytes=_MAX_BYTES, backupCount=_COPIAS, encoding="utf-8")
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%Y-%m-%dT%H:%M:%S"))
    handler.addFilter(_Redactor())
    logger.addHandler(handler)
    return logger
