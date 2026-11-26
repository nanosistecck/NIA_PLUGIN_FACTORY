---
name: factory-security
description: Executa factory-security na NIA Plugin Factory com evidência e checkpoints.
---
# factory-security
Leia PROTOCOL.md e os prompts relacionados. Use apenas contratos verificados.
- Fase 02: Criar estrutura e Git próprio sem remote automático; verificar exclusão no Git pai e arquivos já rastreados. Aceitação: git check-ignore e git status em ambos; nenhum dado privado rastreado.
- Fase 06: Política de caminhos, subprocessos, credenciais, confiança, quotas e auditoria. Aceitação: Testes traversal, reparse, URL perigosa, segredo e falha fechada.
- Fase 17: Ambientes uv isolados, lock por plataforma, instalação revisada e execução isolada. Aceitação: Conflito de versões, dependência ausente, isolamento não confundido com venv.
- Fase 19: Usar formato niateck real; build determinístico quando possível, hash, manifesto e validação de arquivo. Aceitação: Pacote válido e rejeição de zip slip, duplicatas e zip bomb.
- Fase 20: Instalação experimental por interface oficial, backup, smoke test e rollback incluindo dados. Aceitação: Falha mantém versão anterior; produção exige aprovação.
Registre decisões, arquivos, testes, limitações e próxima ação. Não declare sucesso sem evidência.
