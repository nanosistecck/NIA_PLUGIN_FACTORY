# Uso da NIA Plugin Factory

A Factory é independente da NIA: ela pode ser aberta com a NIA fechada. Ela nunca altera o
motor da NIA — apenas lê contratos locais e prepara pacotes `.niateck`.

## Requisitos detectados neste ambiente

Python 3.15.2, Git 2.56.0, uv 0.13.9, OpenCode v2.3.2, PyQt6 6.12, Pydantic 2.14, pytest 9.2.
`pytest-qt` e Codex CLI não estão instalados/detectados; a interface é testada com
`QT_QPA_PLATFORM=offscreen` e a integração de terminal usa somente o OpenCode.

## Instalação e execução (Windows PowerShell)

**Atalhos prontos (duplo clique no Explorador):**

- `INSTALAR.bat` — prepara o ambiente; idempotente; mostra o resultado e espera uma tecla.
- `INICIAR.bat` — abre a interface PyQt6. Aceita argumentos, ex.: `INICIAR.bat --theme light`.

Equivalentes em PowerShell:

```powershell
cd "C:\Users\Administrator\Documents\PROJETOS-DEV\JARVIS\NIA\NIA_PLUGIN_FACTORY"
.\scripts\setup.ps1      # cria .venv, instala apenas deps declaradas (idempotente)
.\scripts\test.ps1       # suíte de testes
.\scripts\diagnose.ps1   # diagnóstico JSON, somente leitura
.\scripts\run.ps1        # abre a interface PyQt6
```

Também é possível executar diretamente:

```powershell
python app\main.py --diagnose
python app\main.py --theme light
python app\main.py
```

## Criar seu primeiro plugin (sem instalar na NIA)

O comando abaixo cria o projeto, a estrutura de trabalho e um pacote `.niateck` válido:

```powershell
python scripts\create_plugin.py --nome meu_primeiro_plugin --versao 1.0.0 --licenca MIT
```

Saída real verificada: `projeto`, `workspace`, `pacote` (em `builds/`), `sha256`,
`validacao: ok` e `instalacao_na_nia: indisponivel (NIA em adaptacao)`.
O adaptador inicial fica em `workspaces/<projeto>/adaptador.py`; edite-o e rode o comando
novamente para gerar uma nova versão do pacote (arquivos existentes são preservados).

Para validar o pacote com o SDK real da NIA, sem instalar nada:

```powershell
python -c "import importlib.util; p='caminho/para/build.niateck'; s=importlib.util.spec_from_file_location('sdk', '../core/niateck.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); print(m.inspecionar(p))"
```

## Fluxo recomendado

1. **Visão geral** — KPIs reais do banco local; sem números fictícios em produção.
2. **Repositórios** — importe um caminho local autorizado ou URL http/https sem credenciais.
   O clone vai para `repositories/` (staging), com revisão fixada e sem hooks/submódulos.
3. **Novo projeto** — nome, origem e revisão; modo integral/seletivo/análise.
4. **OpenCode** — a Factory monta o `argv` oficial (`opencode <workspace> [--session <id>|--continue] [--prompt <texto>]`)
   e abre a TUI original via `QProcess`. Não há chat embutido nem automação de teclado.
5. **Fila** — um job ativo por workspace, com prioridade, leases, cancelamento e retomada.
6. **Builds** — gera `.niateck` determinístico com `manifest.json` + `upstream.json` e valida
   contra as regras reais do `core/niateck.py` da NIA.
7. **Instalação experimental** — temporariamente bloqueada na interface: a NIA está em
   adaptação ao contrato de plugins. O pipeline de build/validação funciona normalmente;
   quando o contrato estiver estável, habilite `instalacao_experimental_habilitada` em
   `config/settings.json`. Nada é escrito na NIA sem essa habilitação e aprovação explícita.
8. **Compatibilidade** — fingerprint dos contratos da NIA e dos repositórios; mudanças geram
   jobs de manutenção em vez de substituir versões funcionais.

## Atalhos e acessibilidade

`Tab`/`Shift+Tab` navegam; `Ctrl+F` foca a busca; `Esc` fecha diálogos/painéis. Foco visível,
estados desabilitados com explicação, contraste verificado nas paletas dark/light.

## Dados e recuperação

- Banco: `database/factory.sqlite` (WAL, foreign keys, migrações transacionais).
- Checkpoints técnicos: `state/CHECKPOINT.json` (gravação atômica).
- Logs: `logs/factory.log` (rotativo, com redação de segredos).
- Locks: `config/factory.lock` (instância única) e `<workspace>/.factory.lock`.
- Backup: `backups/` (cópia online consistente do SQLite).

## Limitações honestas

- Sessões do OpenCode só são retomadas por ID oficial quando a CLI fornece; não há IDs inventados.
- Formato `.niateck` sem verificador de assinatura: assinaturas são recusadas como "pendentes".
- Homologação com SDK real depende de pacote real disponível; fixtures nunca valem como homologação.
- Nenhuma publicação, push, install em produção ou envio de segredo é feito automaticamente.
