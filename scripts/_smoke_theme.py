"""Verifica troca de tema no venv antes de usar a suíte."""
from __future__ import annotations

import os
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication  # noqa: E402

from app.bootstrap import FactoryContext  # noqa: E402
from app.config import Settings  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

app = QApplication([])
ctx = FactoryContext(Settings(RAIZ))
janela = MainWindow(ctx)
janela.show()
for tema in ("dark", "light", "dark", "light"):
    janela.definir_tema(tema)
    app.processEvents()
    print("ok", tema)
janela.close()
ctx.desligamento.executar()
