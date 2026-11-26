# TEST_REPORT

Registro de comandos executados e saídas observadas. Nenhum resultado é marcado como `passed` sem execução real.

## Fase 01 — auditoria (2026-11-26T00:01:21Z)

Comandos executados no diretório da Factory (somente leitura fora dela):

```
python --version            -> Python 3.15.2
py --version                -> Python 3.15.2
python -m pip --version     -> pip 26.2.2 ... (python 3.15)
git --version               -> git version 2.56.0.windows.4
uv --version                -> uv 0.13.9 (6b2d39dcc 2026-11-17 x86_64-pc-windows-msvc)
opencode --version          -> opencode v2.3.2
codex --version             -> (sem saída; não encontrado)
python -c "importlib.metadata..." -> PyQt6 6.12.0, PyQt6-Qt6 6.12.0, pydantic 2.14.2, pytest 9.2.0; pytest-qt ausente (exit 1)
python -c "from PyQt6.QtCore import QT_VERSION_STR" -> Qt 6.12.0
opencode --help             -> subcomandos/flags listados em INVENTORY.md
git -C .. status --porcelain=v1 -> alterações locais pré-existentes na NIA pai (preservadas)
git -C .. check-ignore -v NIA_PLUGIN_FACTORY -> .gitignore:53:NIA_PLUGIN_FACTORY/
git -C .. ls-files NIA_PLUGIN_FACTORY -> (vazio)
git -C .. rev-parse HEAD -> 29ed677dfe97d968a39fa0371e4cda3d0f2c8498
```

Resultado: **auditado** (inventário com versões, caminhos, comandos suportados e lacunas). Nenhuma alteração na NIA pai.
Não é homologação: é baseline.

## Fase 02 e seguintes

(registrar aqui; sempre com comando, saída sanitizada e código de retorno)
