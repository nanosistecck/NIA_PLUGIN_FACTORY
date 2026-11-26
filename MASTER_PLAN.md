# Plano diretor
Factory PyQt6 independente, OpenCode TUI executa, NIA instala e executa plugins. SQLite operacional, JSON/Markdown portáveis, Git próprio, uv, QProcess para workers, launcher Windows para TUI, QFileSystemWatcher, QThreadPool, Pydantic, pytest/pytest-qt. Sem Electron ou servidor permanente.
01. [Auditoria](prompts/01.md) — Inventariar Python, Git, uv, OpenCode/Codex, MCPs, skills, NIA SDK e contratos; testar help/version sem executar código externo.
02. [Git independente](prompts/02.md) — Criar estrutura e Git próprio sem remote automático; verificar exclusão no Git pai e arquivos já rastreados.
03. [Ambiente](prompts/03.md) — Detectar ferramentas e configurar caminhos; scripts setup/run/diagnose/test Windows idempotentes.
04. [Contratos](prompts/04.md) — Modelos Pydantic, schemas versionados, IDs, eventos, transições e interfaces de serviços.
05. [SQLite](prompts/05.md) — Migrações transacionais, WAL quando adequado, foreign keys, backup consistente, fila e índices.
06. [Segurança](prompts/06.md) — Política de caminhos, subprocessos, credenciais, confiança, quotas e auditoria.
07. [Repositórios](prompts/07.md) — Clone/fetch em staging, revisão fixada, metadados, cancelamento e quotas; não executar hooks/submódulos.
08. [Projetos](prompts/08.md) — IDs únicos, workspace separado, locks, arquivamento e exclusão confirmada.
09. [Inventário](prompts/09.md) — Mapear entradas, dependências, UI e capacidades; matriz de equivalência e evidências.
10. [Templates](prompts/10.md) — Gerar estrutura por plugin, planos, estado, patches e biblioteca de componentes.
11. [Prompts](prompts/11.md) — Compor contexto delimitado, revisão SDK, objetivo, critérios, checkpoint e regras; minimizar segredos e tokens.
12. [OpenCode interativo](prompts/12.md) — Verificar CLI real; abrir terminal/TUI no workspace com prompt suportado; fallback copiar prompt.
13. [Sessões](prompts/13.md) — Registrar IDs quando oficiais, retomar ou gerar handoff; reconciliar PID com identidade e horário.
14. [Fila](prompts/14.md) — Uma codificação ativa, prioridade, cancelamento, pausa cooperativa, leases e recuperação.
15. [Progresso](prompts/15.md) — Watcher com debounce, polling limitado de reconciliação, eventos idempotentes, checkpoint atômico.
16. [SDK NIA](prompts/16.md) — Descobrir contrato real, fingerprint e adaptador de leitura; fixture explícita se indisponível.
17. [Dependências](prompts/17.md) — Ambientes uv isolados, lock por plataforma, instalação revisada e execução isolada.
18. [Validação](prompts/18.md) — Testes unitários, integração, paridade funcional, segurança, UI e desempenho.
19. [Pacotes](prompts/19.md) — Usar formato niateck real; build determinístico quando possível, hash, manifesto e validação de arquivo.
20. [Deploy](prompts/20.md) — Instalação experimental por interface oficial, backup, smoke test e rollback incluindo dados.
21. [Versões](prompts/21.md) — SemVer quando compatível, provenance, Git diff, releases locais; publicação explícita.
22. [Design System](prompts/22.md) — Tokens dark/light, componentes Qt acessíveis, ícones locais licenciados, estados e foco.
23. [Janela e dashboard](prompts/23.md) — Implementar shell, navegação, indicadores reais e painel sessão/alertas.
24. [Projetos e repositórios UI](prompts/24.md) — Formulário novo projeto, filtros, detalhes e abas, importação assíncrona.
25. [Fila e OpenCode UI](prompts/25.md) — Tabela fila, prioridade, abrir sessão, copiar prompt, retomar e encerramento seguro.
26. [Builds testes catálogo UI](prompts/26.md) — Tabelas, relatórios, hashes, versões, instalação experimental e filtros.
27. [Configuração histórico diagnóstico UI](prompts/27.md) — Preferências, logs sanitizados, recuperação, tema e acessibilidade.
28. [Monitor NIA](prompts/28.md) — Fingerprint de contratos e alterações locais, debounce, impacto por dependência.
29. [Monitor upstream](prompts/29.md) — Fetch periódico limitado, comparação base/novo/adaptação, staging.
30. [Compatibilidade e reparo](prompts/30.md) — Matriz por revisão SDK/plugin/OS/deps, fila de correção e regressão.
31. [Robustez](prompts/31.md) — Medir CPU/RAM, startup, segurança, crash recovery, processos e quotas.
32. [Homologação](prompts/32.md) — Executar fluxo ponta a ponta com plugin fixture e SDK real quando disponível; documentação e handoff.
