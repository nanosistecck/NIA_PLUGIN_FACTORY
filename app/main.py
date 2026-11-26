# -*- coding: utf-8 -*-
"""Ponto de entrada da NIA Plugin Factory (PyQt6)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

# Permite `python app/main.py` além de `python -m app.main`.
_RAIZ = Path(__file__).resolve().parents[1]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from PyQt6.QtWidgets import QApplication

from app.bootstrap import FactoryContext
from app.config import Settings
from app.controller import FactoryController
from app.lifecycle import sinais_cooperativos
from ui.main_window import MainWindow
from ui.themes import aplicar


def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="nia-plugin-factory")
    p.add_argument("--diagnose", action="store_true", help="imprime diagnóstico em JSON e sai")
    p.add_argument("--theme", choices=("dark", "light"), help="força o tema")
    p.add_argument("--root", help="diretório raiz alternativo da Factory")
    return p.parse_args()


def main(argv: list[str] | None = None) -> int:
    args = _parse()
    settings = Settings.load(args.root)
    if args.theme:
        settings.theme = args.theme
    ctx = FactoryContext(settings)

    if args.diagnose:
        print(json.dumps(ctx.diagnose(), ensure_ascii=False, indent=2))
        ctx.desligamento.executar()
        return 0

    if not ctx.instancia.adquirir():
        print("Já existe uma instância da Factory usando este diretório.", file=sys.stderr)
        ctx.desligamento.executar()
        return 2

    app = QApplication.instance() or QApplication(sys.argv)
    aplicar(app, settings.theme)
    janela = MainWindow(ctx)
    controlador = FactoryController(ctx, janela)
    janela.show()
    controlador.carregar_tudo()
    with sinais_cooperativos(ctx.desligamento.solicitar):
        codigo = app.exec()
    ctx.desligamento.executar()
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
