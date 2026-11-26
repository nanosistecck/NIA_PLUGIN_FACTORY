# DECISIONS

Formato: `Ruling: <decisão> — <motivo> — <custo se errado>`.

## 2026-11-26T00:01:21Z — fase 01

- Ruling: registrar a auditoria como baseline somente leitura da NIA pai — o protocolo exige baseline sem alterar a NIA e existem alterações locais pré-existentes — custo: o fingerprint pode mudar se outro agente modificar a NIA; será revalidado na fase 28.
- Ruling: usar `opencode` v2.3.2 detectado localmente como única interface oficial — Codex CLI não existe neste ambiente e o protocolo proíbe inventar comandos — custo: nenhuma funcionalidade Codex.
- Ruling: tratar `core/niateck.py` e `core/gestor_plugins.py` como contrato real do formato `.niateck`, via adaptador de leitura, sem importar/executar a NIA — o protocolo exige contratos verificados e aFactory é independente — custo: se a NIA mudar o formato, o adaptador precisa ser atualizado (fase 28).
- Ruling: não instalar Context7/GitHub MCP nem pytest-qt automaticamente — não detectados/configurados e a aprovação é exigida — custo: recursos opcionais indisponíveis até autorização; funcionalidade central não depende deles.
- Ruling: adaptar `executing-plans` ao protocolo próprio do projeto (checkpoint em `state/` em vez do workspace `.superpowers/sdd`), porque o plano é `MASTER_PLAN.md` + `prompts/NN.md`, não um plano superpowers com briefs — custo: menos automação, mas compatível com a retomada exigida pelo PROTOCOL.md.
- Ruling: aplicar TDD (teste falha primeiro) por unidade; quando a unidade for puramente documental/config, registrar evidência de comando em vez de teste — custo: documentação não terá teste automatizado, mas terá validação por leitura/comando.

## 2026-11-26T01:35:00Z — integração

- Ruling: implementar `app/controller.py` como ponte sinais->domínio, porque as páginas
  emitiam `carregar_solicitado` sem consumidor, deixando a GUI sem dados reais — custo:
  uma camada adicional a manter, mas sem I/O na thread da GUI.
- Ruling: usar `threading.Thread` + sinais Qt em vez de `QObject + QRunnable`/`QThreadPool`,
  porque a combinação provocou access violation no Windows/PyQt6/Python 3.15 observada em
  execução real — custo: não há pool reutilizável, mas estabilidade e desligamento simples.
- Ruling: marcar a aplicação como **não homologada** em `ACCEPTANCE.md` com itens [P]/[B],
  porque não há TUI real automatizada, plugin `.niateck` real nem medição de CPU/RAM — custo:
  entrega incompleta, porém sem falsa conclusão.

## 2026-11-26T02:00:00Z — revisão final

- Ruling: corrigir o contrato de `Deployment.instalar_experimental` adicionando `ok`/`motivos`
  em vez de enfraquecer a checagem do `PluginManager`, porque o rollback apagava dados reais
  do banco — custo: nenhum, é o contrato já esperado pelo consumidor.
- Ruling: mover `argv()`/`capabilities()` do OpenCode para a thread de trabalho e tratar
  `SecurityError`, porque um clique podia abortar o app ou congelar a GUI por 60s — custo:
  abertura assíncrona (feedback imediato via status bar).
- Ruling: propagar IDs reais de jobs na tabela da fila para cancelar/pausar/reordenar/iniciar
  o job selecionado — custo: um campo paralelo `ids` na página, sem alterar colunas visíveis.

## 2026-11-26T02:30:00Z — continuação

- Ruling: corrigir a causa raiz do crash de stylesheet em vez de fixar a versão do Qt:
  `MainWindow.closeEvent` agora agenda `deleteLater()` das páginas e `themes.aplicar`
  não reaplica a mesma folha — custo: nenhum; verificado com PyQt6 6.12.0 **e** 6.12.1
  (`scripts/test.ps1` → 197 passed em ambos). Pin temporário foi revertido.
- Ruling: corrigir `scripts/setup.ps1` para checar `$LASTEXITCODE` e instalar deps via `uv pip`,
  porque o script anterior reportava sucesso com venv sem `pip` — custo: nenhum.
- Ruling: registrar medições de desempenho offscreen com método explícito; não homologar
  desempenho em GUI visível sem nova execução — custo: meta marcada como parcial.

## 2026-11-26T03:00:00Z — migração e fluxo real

- Ruling: migração v2 do SQLite adicionando `projects.modo` com default `integral`, aceitando
  bancos v1, e alinhando os valores do domínio aos da UI (`integral`, `seletivo`, `analise`) —
  custo: `Recovery` passou a aceitar user_version 1 e 2.
- Ruling: validação e exportação de build passaram a usar o artefato real em `builds/` e
  `QFileDialog` com verificação de hash, em vez de mensagem informativa — custo: nenhum.
- Ruling: homologação com fixture real executada somente em staging/experimental, com
  comparação do fingerprint da NIA antes/depois, sem instalação em produção — custo:
  continua não sendo homologação de plugin real.

## Próximas decisões

Registrar aqui toda decisão técnica tomada durante as fases 02–32.
