# HANDOFF

Data UTC: 2026-11-26T01:40:00Z
Responsável: agente de implementação (sessão atual).
Fase: integração concluída; aplicação executável; **não homologada**.
Revisão Git da Factory antes das correções da revisão final: `0c5b8d8511a04c4d3925173a61b2666a1dec6be5` (sem remote/push).
Baseline da NIA pai: `29ed677dfe97d968a39fa0371e4cda3d0f2c8498` (somente leitura; alterações locais pré-existentes preservadas).

## Evidência

- `scripts/test.ps1` no venv → **209 passed, exit 0**; Python global → **209 passed**; zero warnings.
- `python scripts/create_plugin.py --nome X --versao 1.0.0` gera `.niateck` válido; pacote verificado pelo SDK real da NIA (`ok True`).
- Instalação na NIA bloqueada na UI (`instalacao_experimental_habilitada=false`) até o contrato estabilizar.
- `python app/main.py --diagnose` → exit 0; NIA detectada; fingerprint `9eba9fa6…a090`.
- `powershell -File scripts/diagnose.ps1` → exit 0.
- Smoke offscreen com projeto/job reais → KPI `1`, 1 linha, `screenshots/verify_controller.png`.
- Capturas: `screenshots/factory_1440x900_dark.png`, `factory_960x600_light.png`,
  `verify_integration_dark.png`, `verify_integration_light.png`, `verify_controller.png`.

## Arquitetura entregue

- `app/`: bootstrap, config, lifecycle, logging, controller (ponte GUI->domínio), main.
- `core/`: modelos, segurança, paths, projetos, repositórios, fila, prompts, progresso,
  builds, compatibilidade, atualizações, versões, plugins.
- `integrations/`: runner, Git, OpenCode, NIA (somente leitura/AST), GitHub.
- `services/`: validador `.niateck`, monitor, deploy, recovery, banco, checkpoints.
- `ui/`: temas, widgets, janela principal e 13 páginas.
- `scripts/`: setup/run/diagnose/test (PowerShell). `docs/`: uso, segurança, desempenho, APIs.

## Aviso de remote

`git remote -v` mostra `origin -> https://github.com/nanosistecck/NIA_PLUGIN_FACTORY.git`,
configurado externamente entre sessões (não por esta execução). Nenhum `push`, `fetch` ou
publicação foi executado. `main` está `ahead 1` de `origin/main`. Decisão humana necessária.

## Limitações para o próximo agente

1. Não automatizar teclado/TUI (bloqueio [B] 12); abrir OpenCode via `QProcess`/argv oficial.
2. Itens [P] em `ACCEPTANCE.md`: clone real, DPI, setup repetido, medição CPU/RAM, homologação com plugin real.
3. `pytest-qt` e Codex CLI ausentes; não instalar sem autorização.
4. `modo` do projeto não persistido (sem coluna no esquema; migração v2 pendente).
5. Nenhuma publicação, push, instalação em produção ou envio de segredo foi feito.

## Próxima ação

1. Fazer commit das alterações integradas na Factory (sem remote, sem push).
2. Com autorização/hardware: validar [B] 12, executar `setup.ps1` repetido, medir CPU/RAM
   e homologar com um plugin `.niateck` real e SDK da NIA em ambiente separado.
3. Atualizar `ACCEPTANCE.md` e `state/CHECKPOINT.json` somente com evidência real.
