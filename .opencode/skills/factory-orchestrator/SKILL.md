---
name: factory-orchestrator
description: Executa factory-orchestrator na NIA Plugin Factory com evidência e checkpoints.
---
# factory-orchestrator
Leia PROTOCOL.md e os prompts relacionados. Use apenas contratos verificados.
- Fase 01: Inventariar Python, Git, uv, OpenCode/Codex, MCPs, skills, NIA SDK e contratos; testar help/version sem executar código externo. Aceitação: Inventário com versões, caminhos, comandos suportados e lacunas; baseline sem alterar NIA.
- Fase 04: Modelos Pydantic, schemas versionados, IDs, eventos, transições e interfaces de serviços. Aceitação: Validar exemplos e rejeitar versões inválidas.
- Fase 05: Migrações transacionais, WAL quando adequado, foreign keys, backup consistente, fila e índices. Aceitação: Migração, rollback, concorrência e recuperação de banco.
- Fase 14: Uma codificação ativa, prioridade, cancelamento, pausa cooperativa, leases e recuperação. Aceitação: Reinício, corrida de jobs, cancelamento sem perder estado.
- Fase 15: Watcher com debounce, polling limitado de reconciliação, eventos idempotentes, checkpoint atômico. Aceitação: Arquivo parcial, duplicado, watcher perdido, progresso obsoleto.
- Fase 32: Executar fluxo ponta a ponta com plugin fixture e SDK real quando disponível; documentação e handoff. Aceitação: Testes completos, limitações físicas explícitas, sem falsa conclusão.
Registre decisões, arquivos, testes, limitações e próxima ação. Não declare sucesso sem evidência.
