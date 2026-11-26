---
name: plugin-recovery
description: Executa plugin-recovery na NIA Plugin Factory com evidência e checkpoints.
---
# plugin-recovery
Leia PROTOCOL.md e os prompts relacionados. Use apenas contratos verificados.
- Fase 13: Registrar IDs quando oficiais, retomar ou gerar handoff; reconciliar PID com identidade e horário. Aceitação: Retomada, PID reutilizado, sessão ausente e troca de agente.
- Fase 15: Watcher com debounce, polling limitado de reconciliação, eventos idempotentes, checkpoint atômico. Aceitação: Arquivo parcial, duplicado, watcher perdido, progresso obsoleto.
- Fase 31: Medir CPU/RAM, startup, segurança, crash recovery, processos e quotas. Aceitação: Relatórios reais; testar encerramento e falha de energia simulada.
Registre decisões, arquivos, testes, limitações e próxima ação. Não declare sucesso sem evidência.
