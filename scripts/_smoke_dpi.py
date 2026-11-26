"""Captura de verificação em diferentes escalas de DPI (execução local)."""
from __future__ import annotations

import os
from pathlib import Path
import sys

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)

from PyQt6.QtWidgets import QApplication  # noqa: E402

from app.bootstrap import FactoryContext  # noqa: E402
from app.config import Settings  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


def main() -> None:
    fator = os.environ.get("QT_SCALE_FACTOR", "1.0")
    app = QApplication([])
    ctx = FactoryContext(Settings(RAIZ))
    janela = MainWindow(ctx)
    janela.show()
    app.processEvents()
    destino = RAIZ / "screenshots" / f"dpi_{fator}.png"
    janela.grab().save(str(destino))
    print(destino.name, destino.stat().st_size)
    janela.close()
    ctx.desligamento.executar()


if __name__ == "__main__":
    main()
