# Homologação

Legenda: **[OK]** evidência executada nesta sessão; **[P]** parcial (implementado e testado
em unidade, mas sem validação ponta a ponta do critério); **[B]** bloqueado por condição
real do ambiente ou por exigência de aprovação. Nenhum item é marcado [OK] sem execução.

- [OK] 01 Inventário com versões, caminhos, comandos suportados e lacunas; baseline sem alterar NIA. Evidência: `state/INVENTORY.md`, `diagnose.ps1`.
- [OK] 02 `git check-ignore` no pai e `git status` em ambos; nenhum dado privado rastreado. Evidência: `state/TEST_REPORT.md`.
- [OK] 03 Caminhos com espaços e ferramenta ausente testados; `scripts/setup.ps1` executado duas vezes com exit 0 (corrigido o venv sem pip). Evidência em `logs/setup-final-run{1,2}.txt`.
- [OK] 04 Contratos versionados validam exemplos e rejeitam `schema_version=2`, ID inválido, semver inválido (`test_foundation.py`).
- [OK] 05 Migração idempotente, backup consultável, FKs e concorrência (`test_foundation.py`, `test_core_domain.py`).
- [OK] 06 Traversal, reparse, URL perigosa, segredo e fail-closed (`test_foundation.py`, `test_services.py`).
- [P] 07 Importação de repositório local real com Git inicializado e revisão imutável (`test_local_repository.py`); clone remoto/falha de rede não executado (sem autorização de rede).
- [OK] 08 Dois projetos da mesma origem e recuperação de lock (`test_core_domain.py`).
- [OK] 09 Extrator AST registra funções suportadas e não suportadas com motivo, sem omissão silenciosa (`test_templates_capabilities.py`).
- [OK] 10 Geração por templates idempotente preservando edição do usuário (`test_templates_capabilities.py`).
- [OK] 11 Prompt com delimitador explícito e conteúdo externo como dado; snapshot versionado sem sobrescrever (`test_core_lifecycle.py`).
- [B] 12 Interação real com a TUI do OpenCode no Windows não executada: a política proíbe automatizar teclado. `argv`, versão e capabilities verificados; abertura via `QProcess` preparada.
- [P] 13 `opencode session list --format json` verificado no help e executado (0 sessões); retomada com sessão real e troca de agente não exercitadas.
- [OK] 14 Reinício, corrida de jobs, cancelamento e leases (`test_core_domain.py`).
- [OK] 15 Evento duplicado, arquivo parcial, watcher com debounce e progresso obsoleto (`test_core_lifecycle.py`, `test_services.py`).
- [OK] 16 Contrato real descoberto e validado por paridade: 7 testes comparam o validador da Factory com `core/niateck.py` da NIA. Nenhum contrato inventado.
- [P] 17 Detecção de mudança de dependências validada com `pyproject.toml` local; conflito real de versões e execução isolada com dependências conflitantes não simulados.
- [OK] 18 Relatórios com comando, saída sanitizada e código de retorno em `state/TEST_REPORT.md`.
- [OK] 19 Pacote `.niateck` válido e rejeições testadas no validador da Factory **e no SDK real** (`test_parity.py`, `test_core_lifecycle.py`, `test_services.py`).
- [OK] 20 Backup + staging + smoke test + rollback (`test_services.py`, `test_core_lifecycle.py`); produção continua bloqueada.
- [P] 21 SemVer/provenance/hash testados; publicação corretamente bloqueada sem aprovação, portanto não exercitada.
- [OK] 22 Contraste e foco visível inspecionados em capturas; escalas 125%, 150% e 200% capturadas (`screenshots/dpi_*.png`), sem recorte observado a 200%.
- [OK] 23 Layout verificado em 960x600, 1280x720, 1440x900 e 1920x1080 (`screenshots/factory_1920x1080.png`), sem recorte.
- [P] 24 Importação real pela UI cria projeto com modo e atualiza a tabela (`test_importacao_pela_ui_cria_projeto_com_modo`); erros/cancelamento do fluxo não exercitados com dados reais.
- [P] 25 Ações da fila (iniciar/cancelar/pausar/reordenar) e de builds (validar/exportar) testadas com estado real; OpenCode real não iniciado.
- [P] 26 Botões bloqueados quando requisitos faltam (`test_ui.py`); validação adicional em `test_controller.py`.
- [OK] 27 Persistência de tema/geometria via QSettings e configurações via JSON testada com recriação da janela (`test_ui_extra.py`).
- [OK] 28 Mudança relevante invalida teste; mudança irrelevante não dispara tudo (`test_core_lifecycle.py`).
- [P] 29 Detecção de upstream, impacto e preparação em staging validados com adaptador local (`test_upstream_com_adaptador_local_sem_rede`); fetch remoto periódico não executado.
- [OK] 30 Em fixture: mudança relevante marca plugin incompatível, irrelevante não marca, reparo é enfileirado na fase 30 e a build ativa permanece `validada` (`test_mudanca_de_contrato_gera_reparo_sem_trocar_build`). Produção não exercitada.
- [P] 31 Medido com psutil em offscreen: startup 0.401s, RSS 82.31MB, CPU repouso 0.0% (dentro das metas). Falta repetir em GUI visível e com workers ativos.
- [P] 32 Suíte completa (`209 passed`) e fluxo ponta a ponta com fixture `.niateck` validado pelo SDK real e instalado experimentalmente sem tocar a NIA (`test_e2e_fixture.py`); homologação com plugin real em produção não realizada (NIA em adaptação).

## Resultado consolidado

- Suíte: `scripts/test.ps1` no venv → **209 passed, exit 0** (PyQt6 6.12.1); mesma suíte com Python global/PyQt6 6.12.0 → **209 passed**. Nenhum warning/error na saída.
- Instalação na NIA bloqueada na interface enquanto o contrato está em adaptação (`instalacao_experimental_habilitada=false`); build e validação `.niateck` funcionam normalmente.
- Diagnóstico: `scripts/diagnose.ps1` → exit 0, NIA detectada, fingerprint estável.
- Interface: capturas em `screenshots/` (dark/light, 1440x900/960x600) e `verify_controller.png` com dados reais de projeto/job.
- **Não homologada**: restam itens [P] e o bloqueio [B] 12. Não há falsa conclusão.
