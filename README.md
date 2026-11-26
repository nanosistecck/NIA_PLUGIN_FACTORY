# NIA Plugin Factory

Aplicação desktop PyQt6 independente para importar repositórios, gerenciar projetos de
plugins, preparar prompts/skills, abrir a TUI original do OpenCode, gerenciar fila,
produzir pacotes `.niateck`, testar/instalar experimentalmente na NIA, monitorar contratos
e preservar versões com recuperação.

A Factory funciona com a NIA fechada e **nunca modifica o motor da NIA**.

## Início rápido

**Atalhos:** dê duplo clique em `INSTALAR.bat` (prepara o ambiente) e depois em `INICIAR.bat` (abre a interface).

```powershell
cd "C:\Users\Administrator\Documents\PROJETOS-DEV\JARVIS\NIA\NIA_PLUGIN_FACTORY"
.\scripts\setup.ps1
.\scripts\test.ps1
.\scripts\run.ps1
```

## Documentação

- `START.md` / `PROTOCOL.md` / `AGENTS.md` — regras de execução.
- `MASTER_PLAN.md` / `prompts/01.md` … `32.md` — plano diretor e unidades.
- `ARCHITECTURE.md` / `docs/INTERNAL_APIS.md` — arquitetura e contrato entre módulos.
- `design/` — identidade visual e telas.
- `docs/USAGE.md` — utilização.
- `docs/SECURITY_REPORT.md` / `docs/PERFORMANCE_REPORT.md` — segurança e desempenho.
- `state/` — checkpoint, inventário, decisões, progresso, testes, problemas, handoff.

Git próprio, sem remote configurado. Publicação, push e instalação em produção exigem
aprovação humana explícita. Nenhum segredo é registrado.
