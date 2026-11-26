# Homologação

Legenda: **[OK]** evidência executada nesta sessão; **[P]** parcial (implementado e testado
em unidade, mas sem validação ponta a ponta do critério); **[B]** bloqueado por condição
real do ambiente ou por exigência de aprovação. Nenhum item é marcado [OK] sem execução.

- [OK] 01 Inventário com versões, caminhos, comandos suportados e lacunas; baseline sem alterar NIA. Evidência: `state/INVENTORY.md`, `diagnose.ps1`.
- [OK] 02 `git check-ignore` no pai e `git status` em ambos; nenhum dado privado rastreado. Evidência: `state/TEST_REPORT.md`.
- [P] 03 Caminhos com espaços e ferramenta ausente testados (`test_build_argv`, `gh` ausente); `setup.ps1` repetido não executado.
- [OK] 04 Contratos versionados validam exemplos e rejeitam `schema_version=2`, ID inválido, semver inválido (`test_foundation.py`).
- [OK] 05 Migração idempotente, backup consultável, FKs e concorrência (`test_foundation.py`, `test_core_domain.py`).
- [OK] 06 Traversal, reparse, URL perigosa, segredo e fail-closed (`test_foundation.py`, `test_services.py`).
- [P] 07 Clone via adaptador com revisão fixada e sem hooks/submódulos testado com runner falso; clone de fixture local real não executado (sem autorização de rede/clone).
- [OK] 08 Dois projetos da mesma origem e recuperação de lock (`test_core_domain.py`).
- [P] 09 Mapeador de capacidades implementado; fixture com funções suportadas/não suportadas não executada ponta a ponta.
- [P] 10 Geração de estrutura por plugin implementada via templates; idempotência sem sobrescrever alterações não validada em fluxo real.
- [OK] 11 Prompt com delimitador explícito e conteúdo externo como dado; snapshot versionado sem sobrescrever (`test_core_lifecycle.py`).
- [B] 12 Interação real com a TUI do OpenCode no Windows não executada: a política proíbe automatizar teclado. `argv`, versão e capabilities verificados; abertura via `QProcess` preparada.
- [P] 13 Retomada por ID oficial e reconciliação de PID implementadas/testadas; troca real de agente não exercitada.
- [OK] 14 Reinício, corrida de jobs, cancelamento e leases (`test_core_domain.py`).
- [OK] 15 Evento duplicado, arquivo parcial, watcher com debounce e progresso obsoleto (`test_core_lifecycle.py`, `test_services.py`).
- [OK] 16 Contrato real descoberto em `core/niateck.py` e `core/gestor_plugins.py` da NIA; fingerprint no `diagnose.ps1`. Nenhum contrato inventado.
- [P] 17 Ambientes isolados por adaptador e checagem de dependências implementadas; conflito real de versões não simulado.
- [OK] 18 Relatórios com comando, saída sanitizada e código de retorno em `state/TEST_REPORT.md`.
- [OK] 19 Pacote `.niateck` válido e rejeição de zip-slip, duplicata, bomba, assinatura pendente e sem licença (`test_core_lifecycle.py`, `test_services.py`).
- [OK] 20 Backup + staging + smoke test + rollback (`test_services.py`, `test_core_lifecycle.py`); produção continua bloqueada.
- [P] 21 SemVer/provenance/hash testados; publicação corretamente bloqueada sem aprovação, portanto não exercitada.
- [P] 22 Contraste das paletas e foco visível verificados por inspeção de capturas; DPI 125/150/200% não medidos.
- [P] 23 Layout em 960x600 e 1440x900 verificado por captura; largura 1280 e demais escalas não capturadas.
- [P] 24 Fluxo de criação/erro/vazio/cancelamento implementado; teste de UI com ctx falso cobre estados, não fluxo real de importação.
- [P] 25 Ações refletem capacidade detectada e estado do processo (status bar, botões desabilitados); OpenCode real não iniciado.
- [P] 26 Botões bloqueados quando requisitos faltam (`test_ui.py`); validação adicional em `test_controller.py`.
- [P] 27 Persistência de tema/geometria via QSettings e configurações via JSON salvas; restauração completa após reinício real não executada.
- [OK] 28 Mudança relevante invalida teste; mudança irrelevante não dispara tudo (`test_core_lifecycle.py`).
- [P] 29 Detecção de upstream e preparação em staging testadas com adaptadores; fetch periódico real não executado.
- [P] 30 Matriz e enfileiramento de reparo testados; falha real mantendo versão ativa não exercitada em ambiente de produção.
- [P] 31 CPU/RAM/startup não medidos: sem `psutil`, o coletor devolve `None` com motivo. Nenhum número inventado.
- [P] 32 Suíte completa executada (`182 passed`) e fluxo com projeto/job reais verificado por captura; homologação com plugin `.niateck` real e SDK em produção não realizada.

## Resultado consolidado

- Suíte: `python -m pytest -o addopts='' -q --tb=no` → **182 passed** (após correções da revisão final).
- Diagnóstico: `scripts/diagnose.ps1` → exit 0, NIA detectada, fingerprint estável.
- Interface: capturas em `screenshots/` (dark/light, 1440x900/960x600) e `verify_controller.png` com dados reais de projeto/job.
- **Não homologada**: restam itens [P] e o bloqueio [B] 12. Não há falsa conclusão.
