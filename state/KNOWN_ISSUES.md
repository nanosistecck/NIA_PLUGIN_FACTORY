# KNOWN_ISSUES

Registro de limitações reais encontradas. Nenhuma é escondida.

- 2026-11-26 — **Corrigido**: modo do projeto agora persistido (migração v2) e os valores
  alinhados à UI (`integral`, `seletivo`, `analise`). Antes, `seletivo`/`analise` eram rejeitados
  pelo domínio, embora oferecidos na tela. Ver `test_projeto_persiste_modo`.
- 2026-11-26 — Ambiente: `pytest-qt` e Codex CLI ausentes; testes de UI usam
  `QT_QPA_PLATFORM=offscreen` e integração de terminal é somente OpenCode.
- 2026-11-26 — Unidade A2: `verificar_upstream` espera adaptador com `fetch(url)` retornando `{"revisao", "alteracoes"}`; integração com o `GitAdapter` real pode exigir clone prévio. Ajuste de integração pendente na fase 29.
- 2026-11-26 — Unidade A2: `rollback` local restaura staging/estado do plugin, mas não reconstrói automaticamente o banco; sem aprovação para produção.
- 2026-11-26 — Unidade D: sem `psutil`, métricas de CPU/RAM retornam `None` com motivo explícito; nenhum número é estimado.
- 2026-11-26 — Unidade D: aprovação de produção/publicação é registrada em memória + `audit_log`, mas o fluxo de produção em si não foi implementado (fora de escopo até autorização).
- 2026-11-26 — Foi detectado um remote `origin` configurado externamente
  (`https://github.com/nanosistecck/NIA_PLUGIN_FACTORY.git`) entre sessões; **não foi criado
  por esta execução e nenhum push/fetch/publicação foi realizado**. `main` está à frente de
  `origin/main`. Requer decisão humana: manter, remover ou sincronizar.
- 2026-11-26 — Corrigido: reaplicar stylesheet com widgets obsoletos causava access violation
  em sessões longas de teste. `closeEvent` libera páginas e `aplicar` evita reaplicar a mesma
  folha; suíte passa com PyQt6 6.12.0 e 6.12.1. Nenhuma versão precisa ser fixada.
- 2026-11-26 — Ambiente de teste: `QT_QPA_PLATFORM=offscreen` no Windows não enumera fontes
  sem `QT_QPA_FONTDIR`; os testes definem o diretório de fontes. Limitação do teste, não do app.
- 2026-11-26 — Corrigido: `QObject + QRunnable` com `QThreadPool` causava access violation;
  o controlador passou a usar `threading.Thread` + sinais Qt. Nenhum erro foi ocultado.
- 2026-11-26 — Contrato da NIA: assinaturas em `.niateck` são recusadas como pendentes
  (não há verificador disponível); comportamento intencional e alinhado ao SDK real.
