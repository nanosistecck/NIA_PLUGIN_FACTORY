# Relatório de segurança — NIA Plugin Factory

Escopo: código da Factory. A NIA pai é tratada como somente leitura. Nenhuma operação
destrutiva, publicação, instalação em produção ou envio de dados foi executada.

## Controles implementados

| Controle | Onde | Comportamento |
|---|---|---|
| Caminhos | `core/security.ensure_within` | rejeita travessia, absolutos fora da raiz e links/junctions |
| URLs | `core/security.safe_url` | só http/https, sem credenciais embutidas |
| Subprocessos | `core/security.build_argv`, `integrations.process.RealRunner` | `argv` lista, `shell=False`, `cwd` validado, timeout |
| Segredos em log | `app/logging_setup._Redactor`, `core/security.redact` | Bearer, gh*/github_pat*, sk-*, AKIA e `token=`/`senha=` redacionados |
| Pacotes | `services/validation.ValidadorPacote` | rejeita zip-slip, symlink, colisão, nome reservado, duplicatas, zip bomb (32MiB/200/64MiB) |
| Assinatura | validador e SDK real | sem verificador => recusada como pendente |
| Git | `integrations/git.GitAdapter` | sem submódulos, hooks desativados, revisão fixada |
| Locks | `services/checkpoints.FileLock` | um escritor, recuperação de lock órfão por PID/idade |
| Estado | `services/checkpoints.atomic_write_json` | temp + fsync + replace; sem gravação parcial |
| Deploy | `services/deployment.Deployment` | backup + staging + smoke test; produção exige aprovação |
| Isolamento | `app/bootstrap.FactoryContext` | adaptadores injetados; venv **não** é sandbox de confiança |

## Limitações / riscos residuais

- `uv`/`pytest-qt`/Codex/Context7/GitHub MCP não foram instalados automaticamente (origem e
  autorização não verificadas nesta sessão).
- Venv é isolamento de dependências, não de sistema operacional: execução de código não
  confiável permanece bloqueada até que isolamento verificável exista.
- O validador espelha o contrato local da NIA; se a NIA mudar, o fingerprint detecta a mudança
  e gera trabalho de manutenção (fase 28/30), sem substituir a versão ativa.
- Nenhuma assinatura criptográfica é aceita como prova de autoria sem verificador disponível.

## Evidência

Comandos e resultados reais estão em `state/TEST_REPORT.md`. Testes de segurança devem ser
executados com `scripts/test.ps1` antes de qualquer homologação.
