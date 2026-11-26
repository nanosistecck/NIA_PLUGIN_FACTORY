# CHANGELOG

## 2026-11-26T00:01:21Z — Fase 01 (auditoria)

- Criados/atualizados: `state/INVENTORY.md`, `state/DECISIONS.md`, `state/TEST_REPORT.md`, `state/PROGRESS.md`, `state/HANDOFF.md`, `state/CHECKPOINT.json`.
- Nenhum código de aplicação criado ainda. Nenhum arquivo fora da Factory alterado.
- Evidência: versões de Python/Git/uv/OpenCode/Qt/Pydantic/pytest; help do OpenCode; leitura de `core/niateck.py` e `core/gestor_plugins.py`; `git check-ignore` confirmando exclusão da Factory no Git pai.

## 2026-11-26T00:10:00Z — Fase 02 (Git independente)

- `git init -b main`, configuração local de autor, commit inicial `e3197ef`, sem remote.
- Nenhum arquivo da NIA pai tocado; Factory permanece ignorada no Git pai.

## 2026-11-26T00:20:00Z — Fundação (fases 03–06 parciais)

- Criados: `pyproject.toml`, `.gitattributes`, `core/models.py`, `core/security.py`,
  `services/database.py`, `services/checkpoints.py`, `app/config.py`, `app/logging_setup.py`,
  `app/lifecycle.py`, `app/bootstrap.py`, `app/main.py`, `scripts/{setup,run,diagnose,test}.ps1`,
  `docs/INTERNAL_APIS.md`, `docs/USAGE.md`, `docs/SECURITY_REPORT.md`, `docs/PERFORMANCE_REPORT.md`,
  `tests/test_foundation.py`, `tests/test_app.py`.
- `README.md` atualizado de "somente especificações" para aplicação executável.
- Testes: 19 + 6 passed (ver `state/TEST_REPORT.md`).
- Unidades A1/A2/B/C/D delegadas em paralelo com donos de arquivo exclusivos.

## 2026-11-26T01:35:00Z — Integração e verificação

- Criados: todas as unidades A1/A2/B/C/D (`core/`, `integrations/`, `services/`, `ui/`, testes).
- Criado `app/controller.py`: ponte entre sinais das páginas e o domínio; execução em threads
  com entrega por sinais Qt (corrige aplicação que abria sem carregar dados reais).
- `app/main.py` passou a instanciar o controlador e carregar o dashboard; corrigido o
  entrypoint direto (`sys.path`) e os scripts `run.ps1`/`diagnose.ps1` para `-m app.main`.
- `.gitignore`: ignorados `config/ui.ini` e `config/factory.lock`.
- `ACCEPTANCE.md` reescrito com status [OK]/[P]/[B] e evidências.
- Capturas adicionadas: `screenshots/verify_integration_{dark,light}.png` e `verify_controller.png`.
- Testes: 47 (A1) + 22 (A2) + 26 (B) + 27 (D) + 27 (C) + 3 (controller) + 19 + 6 = 177 passed.

## 2026-11-26T03:05:00Z — continuação final

- `services/database.py`: migração v2 com `projects.modo`.
- `core/project_manager.py`: persiste modo; valores alinhados à UI (`integral`, `seletivo`, `analise`).
- `services/recovery.py`: aceita esquema v1 e v2.
- `app/controller.py`: validação e exportação de builds com artefato real, `QFileDialog` e hash.
- `ui/main_window.py`: limpeza reforçada de widgets no `closeEvent` (estabilidade Qt).
- Novos testes: `test_parity.py`, `test_templates_capabilities.py`, `test_ui_extra.py`,
  `test_local_repository.py`, `test_e2e_fixture.py`, `test_controller.py` estendido.
- Scripts de verificação: `_smoke_dpi.py`, `_smoke_theme.py`, `measure_performance.py`.
- Capturas: `screenshots/dpi_*.png`, `factory_1920x1080.png`.
- Suíte final: **202 passed** (venv e global).

## 2026-11-26T03:30:00Z — verificações adicionais

- Criados `tests/test_continuation.py` e `scripts/_smoke_argv.py`.
- Validados upstream local/staging, dependências, impacto de contrato com reparo, importação
  pela UI, pausa/reordenação da fila e argv sem shell.
- Suíte: **208 passed** (venv e global).

## 2026-11-26T04:15:00Z — atalhos Windows

- Criados `INSTALAR.bat` (executa `scripts/setup.ps1`) e `INICIAR.bat` (executa `scripts/run.ps1`,
  repassa argumentos) na raiz da Factory, com CRLF e `chcp 65001`.
- Testes reais: `INSTALAR.bat` exit 0 (instalação idempotente) e `INICIAR.bat --diagnose` exit 0.
- `README.md` e `docs/USAGE.md` atualizados com os atalhos.
