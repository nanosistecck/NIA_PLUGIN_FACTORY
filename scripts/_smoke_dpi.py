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
    tamanho = os.environ.get("SMOKE_SIZE", "")
    if "x" in tamanho:
        largura, altura = (int(parte) for parte in tamanho.split("x", 1))
        janela.resize(largura, altura)
    app.processEvents()
    nome = os.environ.get("SMOKE_NAME") or f"dpi_{fator}"
    destino = RAIZ / "screenshots" / f"{nome}.png"
    janela.grab().save(str(destino))
    print(destino.name, destino.stat().st_size)
    janela.close()
    ctx.desligamento.executar()


if __name__ == "__main__":
    main()
