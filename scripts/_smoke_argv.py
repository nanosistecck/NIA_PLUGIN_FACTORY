"""Verifica execução por argv (sem shell), preservando argumentos com espaços."""
from __future__ import annotations

import json
import sys
from pathlib import Path

destino = Path(sys.argv[1])
destino.write_text(json.dumps(sys.argv[2:], ensure_ascii=False), encoding="utf-8")
