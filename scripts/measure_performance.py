"""Medição real de startup, RAM e CPU em repouso (sem números estimados)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import time

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

import psutil  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from app.bootstrap import FactoryContext  # noqa: E402
from app.config import Settings  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


def main() -> None:
    processo = psutil.Process(os.getpid())
    processo.cpu_percent(None)
    inicio = time.perf_counter()
    app = QApplication([])
    ctx = FactoryContext(Settings(RAIZ))
    janela = MainWindow(ctx)
    janela.show()
    app.processEvents()
    startup = time.perf_counter() - inicio

    for _ in range(50):
        app.processEvents()
        time.sleep(0.02)
    cpu = processo.cpu_percent(interval=1.0)
    rss_mb = processo.memory_info().rss / (1024 * 1024)

    resultado = {
        "metodo": "QApplication->primeiro processEvents em offscreen; psutil RSS e cpu_percent(1s)",
        "plataforma": sys.platform,
        "python": sys.version.split()[0],
        "startup_segundos": round(startup, 3),
        "rss_mb": round(rss_mb, 2),
        "cpu_repouso_percent": cpu,
        "meta_startup_s": 3.0,
        "meta_ram_mb": 150.0,
        "meta_cpu_percent": 1.0,
        "startup_dentro_da_meta": startup <= 3.0,
        "ram_dentro_da_meta": rss_mb <= 150.0,
        "cpu_dentro_da_meta": cpu <= 1.0,
    }
    destino = RAIZ / "logs" / "performance.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    janela.close()
    ctx.desligamento.executar()


if __name__ == "__main__":
    main()
