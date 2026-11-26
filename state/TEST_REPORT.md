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

## Fundação (2026-11-26T00:20:00Z)

```
python -m pytest tests/test_foundation.py -q  ->  ................... [100%] (19 passed), exit 0
python -m pytest tests/test_app.py -q         ->  ...... [100%] (6 passed), exit 0
```

Observação: o primeiro run de `tests/test_foundation.py` falhou corretamente com
`ModuleNotFoundError: No module named 'core.models'` (RED); após correção de um teste
incompatível com Windows (`os.islink` não existe — use `os.path.islink`) e de defaults de
timestamp no SQLite, a suíte ficou verde (GREEN).

## Unidades paralelas e integração (2026-11-26T01:35:00Z)

```
test_core_domain.py   -> 47 passed   (TDD RED: ModuleNotFoundError -> GREEN)
test_core_lifecycle.py-> 22 passed   (TDD RED: 22 failed -> GREEN)
test_integrations.py  -> 26 passed   (TDD RED: ModuleNotFoundError -> GREEN)
test_services.py      -> 27 passed   (TDD RED: 27 failed -> GREEN)
test_ui.py            -> 27 passed   (TDD RED: 27 failed -> GREEN)
test_controller.py    -> 3 passed
python -m pytest -q   -> 177 passed  (suíte completa, executada após integração)
python app/main.py --diagnose -> exit 0; JSON com NIA disponível e fingerprint SHA-256
powershell -File scripts/diagnose.ps1 > diagnostics.json -> exit 0; arquivo removido depois
smoke offscreen (ctx real + projeto/job) -> KPI "1", 1 linha, screenshots/verify_controller.png (42505 bytes)
```

Correção real registrada: a primeira versão do controlador usava `QObject + QRunnable` com
`QThreadPool`; no Windows/PyQt6/Python 3.15 isso provocou `Windows fatal exception: access
violation`. Substituído por `threading.Thread` com sinais Qt (entrega queued), estável nos
testes. Nenhum erro foi escondido; a falha foi reproduzida e corrigida antes de marcar verde.

## Revisão final (2026-11-26T02:00:00Z)

```
RED  (6 testes): C1 ok/motivos ausentes, C1 integração PluginManager, C2 abrir_opencode,
                  I1 ids da fila, I2 iniciar job, I3 ações builds/catálogo -> 6 falhas esperadas
GREEN (6 testes): corrigidos deployment.py, controller.py, queue_engine.py, ui/pages/queue.py
python -m pytest -o addopts='' -q --tb=no -> 182 passed in 53.93s
```

Achados da revisão (todos com evidência em arquivo:linha) foram corrigidos; nenhum foi
escondido. Ver `state/DECISIONS.md` e `state/KNOWN_ISSUES.md`.

## Continuação (2026-11-26T02:35:00Z)

```
python -m pytest -o addopts='' -q --tb=no                  -> 197 passed (global, PyQt6 6.12.0)
scripts/setup.ps1 (run1/run2)                             -> exit 0 / exit 0 (Python 3.15.2)
scripts/test.ps1 no venv (PyQt6 6.12.0)                   -> 197 passed, exit 0
scripts/test.ps1 no venv (PyQt6 6.12.1)                   -> 197 passed, exit 0
python scripts/measure_performance.py                     -> startup 0.401s, RSS 82.31MB, CPU 0.0%
opencode session list --help / listar_sessoes() real       -> flags confirmadas; [] sessões
test_parity.py (validador Factory vs core/niateck.py real) -> 7 passed
test_templates_capabilities.py                             -> 4 passed
test_ui_extra.py                                           -> 3 passed
test_local_repository.py                                   -> 1 passed (git local real)
DPI offscreen 1.25/1.5/2.0                                -> screenshots/dpi_*.png geradas
```

Falha real encontrada e corrigida na suíte do venv: access violation ao reaplicar
stylesheet com widgets obsoletos. Corrigido em `ui/themes.py` (cache da folha) e
`ui/main_window.py` (`deleteLater` das páginas no `closeEvent`), verificado nas duas versões.

## Migração v2 e fluxo real (2026-11-26T03:05:00Z)

```
test_projeto_persiste_modo / test_migracao_v2 / test_migrate_is_idempotent -> 3 passed
test_validar_e_exportar_build_com_artefato -> 1 passed (artefato real + hash confere)
test_e2e_fixture -> 1 passed (build validada por Factory e SDK real; install experimental; NIA inalterada)
test_verificar_integridade_aceita_esquema_v1_e_v2 -> 1 passed
scripts/test.ps1 (venv, PyQt6 6.12.1) -> 202 passed, exit 0
python -m pytest -o addopts='' -q (global, 6.12.0) -> 202 passed
screenshots/factory_1920x1080.png -> 55220 bytes
```

Correções: `services/recovery.py` aceita user_version 1 e 2; `MainWindow.closeEvent` força
`sendPostedEvents(DeferredDelete)` para estabilizar troca de tema em sessões longas.

## Verificações adicionais (2026-11-26T03:30:00Z)

```
tests/test_continuation.py -> 6 passed
scripts/test.ps1 (venv)    -> 208 passed, exit 0
python -m pytest (global)  -> 208 passed
```

Cobertura: upstream via adaptador local sem rede, mudança de dependências, contrato alterado
gerando reparo sem trocar a build ativa, importação pela UI com modo persistido, pausa e
reordenação da fila, e `QProcess_start` com argumento contendo espaço (sem shell).

## Finalização (2026-11-26T04:00:00Z)

```
python -m pytest -o addopts='' -q --tb=short        -> 209 passed, 0 warnings
scripts/test.ps1 (venv)                            -> 209 passed, exit 0, 0 warnings/erros
python scripts/create_plugin.py --nome meu_primeiro_plugin ... -> validacao "ok", pacote gerado
SDK real (core/niateck.py) no pacote gerado         -> ok True, id meu_primeiro_plugin, versao 1.0.0
python app/main.py --diagnose                      -> exit 0 (executado anteriormente; sem alteração de contrato)
```

## Fase 02 e seguintes

(registrar aqui; sempre com comando, saída sanitizada e código de retorno)
