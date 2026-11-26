# DECISIONS

Formato: `Ruling: <decisão> — <motivo> — <custo se errado>`.

## 2026-11-26T00:01:21Z — fase 01

- Ruling: registrar a auditoria como baseline somente leitura da NIA pai — o protocolo exige baseline sem alterar a NIA e existem alterações locais pré-existentes — custo: o fingerprint pode mudar se outro agente modificar a NIA; será revalidado na fase 28.
- Ruling: usar `opencode` v2.3.2 detectado localmente como única interface oficial — Codex CLI não existe neste ambiente e o protocolo proíbe inventar comandos — custo: nenhuma funcionalidade Codex.
- Ruling: tratar `core/niateck.py` e `core/gestor_plugins.py` como contrato real do formato `.niateck`, via adaptador de leitura, sem importar/executar a NIA — o protocolo exige contratos verificados e aFactory é independente — custo: se a NIA mudar o formato, o adaptador precisa ser atualizado (fase 28).
- Ruling: não instalar Context7/GitHub MCP nem pytest-qt automaticamente — não detectados/configurados e a aprovação é exigida — custo: recursos opcionais indisponíveis até autorização; funcionalidade central não depende deles.
- Ruling: adaptar `executing-plans` ao protocolo próprio do projeto (checkpoint em `state/` em vez do workspace `.superpowers/sdd`), porque o plano é `MASTER_PLAN.md` + `prompts/NN.md`, não um plano superpowers com briefs — custo: menos automação, mas compatível com a retomada exigida pelo PROTOCOL.md.
- Ruling: aplicar TDD (teste falha primeiro) por unidade; quando a unidade for puramente documental/config, registrar evidência de comando em vez de teste — custo: documentação não terá teste automatizado, mas terá validação por leitura/comando.

## Próximas decisões

Registrar aqui toda decisão técnicatomada durante as fases 02–32.
