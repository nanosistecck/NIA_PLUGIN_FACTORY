# INVENTORY — NIA Plugin Factory

Auditoria inicial (fase 01), executada 2026-11-26T00:01:21Z.
Responsável: agente de implementação (sessão atual).
Escopo: somente leitura fora de `NIA_PLUGIN_FACTORY`. Nenhum arquivo da NIA pai foi alterado.
Baseline pai: HEAD `29ed677dfe97d968a39fa0371e4cda3d0f2c8498` (com alterações locais pré-existentes — preservadas).

## Ferramentas (comandos reais executados)

| Ferramenta | Versão detectada | Caminho | Comandos verificados |
|---|---|---|---|
| Python | 3.15.2 | `C:\Users\Administrator\AppData\Local\Programs\Python\Python315\python.exe` | `python --version`, `py --version`, `python -m pip --version` (pip 26.2.2) |
| Git | 2.56.0.windows.4 | `C:\Program Files\Git\cmd\git.exe` | `git --version`, `git status`, `git check-ignore`, `git ls-files`, `git rev-parse` |
| uv | 0.13.9 (6b2d39dcc 2026-11-17) | `C:\Users\Administrator\AppData\Local\Microsoft\WinGet\Links\uv.exe` | `uv --version` |
| OpenCode | v2.3.2 | `C:\Users\Administrator\AppData\Roaming\npm\opencode.ps1` | `opencode --version`, `opencode --help` |
| Codex CLI | **não encontrado** | — | `codex --version` (sem saída) |
| Qt (PyQt6) | 6.12.0 / Qt 6.12.0 | site-packages global | `importlib.metadata`, `PyQt6.QtCore.QT_VERSION_STR` |
| Pydantic | 2.14.2 | site-packages global | `importlib.metadata` |
| pytest | 9.2.0 | site-packages global | `importlib.metadata` |
| pytest-qt | **ausente** | — | `importlib.util.find_spec('pytestqt') == False` |

## OpenCode — comandos suportados (de `opencode --help`, não inventados)

Flags úteis para a Factory: `--help`, `--version`, `--standalone`, `--server <url>`, `--auto`, `--continue/-c`, `--session/-s <id>`, `--prompt <texto>`, `--wizard`, `--completions`, `--log-level`, `--print-logs`, `<diretório>` opcional.
Subcomandos: `upgrade/update`, `uninstall`, `acp`, `api`, `auth`, `mcp`, `plugin`, `models`, `stats`, `mini`, `run`, `session`, `service`, `reload`, `pair`, `serve`.
Decisão: a Factory abrirá a TUI oficial com `opencode [diretório] [--session <id> | --continue] [--prompt <texto>]`, via `QProcess` sem shell. Não haverá interface de chat substituta.

## NIA pai — SDK e contratos reais (descobertos, não inventados)

- `core/niateck.py` — inspetor somente leitura do formato `.niateck`. Constantes reais: `LIMITE_BYTES=32MiB`, `LIMITE_ARQUIVOS=200`, `LIMITE_EXPANSAO=64MiB`. IDs: `^[a-z][a-z0-9_]{0,63}$`; versão: `^\d+\.\d+\.\d+$`. Exige `manifest.json` + `upstream.json`, `api == 1`, `licenca`, `adaptador` presente no pacote, hashes SHA-256 conferidos, sem symlink/travessia/colisão/nome reservado do Windows, sem credencial em URL. Assinatura sem verificador => recusada ("pendente").
- `core/gestor_plugins.py` — `GerenciadorPlugins(raiz)` com `preparar`, `instalar`, `ativar`, `desativar`, `remover`, `reparar`, `recuperar`, `inventario`. Diretórios: `staging`, `instalados`, `removidos`, `versoes`, `venvs`; estado atômico em `estado.json` (temp + fsync + `os.replace`).
- `core/plugin_sdk.py`, `core/contrato_universal.py`, `core/capability_gateway.py`, `core/permissoes_ferramentas.py` — presentes como arquivos não rastreados; a integração será por adaptador de leitura, com fingerprint, sem importar/executar código da NIA.
- Testes de referência: `tests/test_niateck.py`, `tests/test_gestor_plugins.py`.
- `NIA_PLUGIN_FACTORY/` está **ignorado** pelo Git pai (`.gitignore:53: NIA_PLUGIN_FACTORY/`) e não possui arquivos rastreados no pai. Nenhuma alteração ao `.gitignore` pai foi necessária.

## Skills e configuração

- 22 skills locais em `.opencode/skills/` (factory-orchestrator, factory-security, factory-performance, factory-ui-designer, nia-sdk-integrator, nia-evolution-monitor, nia-ui-designer, opencode-session-manager, plugin-architect, plugin-developer, plugin-validator, plugin-packager, plugin-deployer, plugin-compatibility, plugin-auto-repair, plugin-recovery, repository-importer, repository-analyzer, capability-extractor, prompt-composer, regression-validator, upstream-monitor). Nenhuma foi removida ou substituída.
- Comandos/agentes locais preservados: `.opencode/agents/safe-evolution.md`, `.opencode/commands/evoluir-seguro.md`, `.opencode/safe-evolution/*`.
- MCPs disponíveis no harness desta sessão: Serena, Playwright, shadcn, opencode (além do catálogo interno). Context7 e GitHub MCP **não** aparecem configurados nesta sessão — não serão instalados automaticamente (PROTOCOL.md).
- Skills globais relevantes carregadas: `executing-plans`, `test-driven-development`; `design-studio`/`pyqt6-ui-designer` serão carregadas antes de qualquer código de UI.

## Lacunas / bloqueios conhecidos

1. `pytest-qt` ausente: testes de UI poderão usar `QApplication` com `QT_QPA_PLATFORM=offscreen` diretamente, ou registrar dependência opcional. Não instalar sem necessidade.
2. Codex CLI ausente: integração restrita ao OpenCode detectado.
3. Nenhum `.niateck` de produção foi encontrado na raiz; akan usar fixture explícito apenas para testes, nunca para homologação real (fase 32).
4. A NIA possui alterações locais não commitadas: baseline é o estado atual, somente leitura.

## Atualização (integração real — unidade B)

- `opencode --version` executado pelo adaptador → `opencode v2.3.2`.
- `capabilities()` confirmou no help real: `--session/-s`, `--continue/-c`, `--prompt`, subcomando `session`, argumento `directory`.
- `argv()` gerado → `('opencode', '<workspace>', '--prompt', 'Olá')`.
- `NiaAdapter`: `disponivel=True`, fingerprint combinado SHA-256 `9eba9fa6…a090`; constantes reais extraídas por AST: `API`, `VERSAO`, `METODOS`, `LIMITE_BYTES/ARQUIVOS/EXPANSAO`, `TIPOS_ESQUEMA`. Nenhum import/exec da NIA.
- `GitHubAdapter.disponivel()` → `False` (`gh` não encontrado; nada instalado).

## Evidências

- Comandos e saídas registrados em `state/TEST_REPORT.md`.
- Próxima ação: integrar unidades D e C, executar diagnose e capturas de UI.
