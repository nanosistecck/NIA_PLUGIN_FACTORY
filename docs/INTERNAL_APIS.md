# Interfaces internas (contrato entre módulos)

Este arquivo é a autoridade de integração entre as unidades de trabalho. Todo módulo
deve ser importável sem side effects e receber dependências por construtor.

## Já implementado (fundação — não alterar assinaturas)

- `core.models`: `Project`, `Repository`, `Capability`, `Job`, `Event`, `Build`, `Session`, `ValidationError`, `validar_id`.
- `core.security`: `SecurityError`, `ensure_within(root, candidate) -> Path`, `safe_url(url) -> str`, `build_argv(program, args, cwd=None) -> tuple[str, ...]`, `redact(text) -> str`.
- `services.database.Database(caminho)`: `migrate()`, `user_version`, `insert(tabela, dados) -> str`, `get(tabela, id) -> dict|None`, `update(tabela, id, dados) -> bool`, `query(sql, params=()) -> list[dict]`, `execute(sql, params=())`, `ingest_event(...) -> bool`, `backup(destino) -> Path`, `transaction()`, `connection`, `close()`.
- `services.checkpoints`: `atomic_write_json(caminho, dados) -> Path`, `FileLock(caminho).acquire(timeout=0) -> bool`, `.release()`, `.possui`.

## Configuração (implementada pelo orquestrador)

`app.config.Settings`:
- `root`, `data_dir`, `database_path`, `repositories_dir`, `workspaces_dir`, `builds_dir`, `backups_dir`, `logs_dir`, `config_dir`, `nia_root`, `opencode_cmd`, `theme`, `upstream_urls`.
- `Settings.load(root=None) -> Settings`, `Settings.save() -> None`, `Settings.banco() -> Database` (cria e migra).
- Convenção: diretórios runtime em `/repositories`, `/workspaces`, `/builds`, `/backups`, `/logs`, `/database`, `/config` (já ignorados pelo `.gitignore` da Factory).

## Núcleo (unidade A) — `core/*.py`

Todas as classes recebem `db: Database` e `settings: Settings` (ou adaptadores injetados).
Nenhuma executa subprocesso diretamente; usam adaptadores de `integrations/`.

- `core.paths`: `workspace_para(settings, project_id) -> Path`, `staging_para(settings, repo_id) -> Path`, `validar_caminho_local(caminho, *, permitir_fora=False) -> Path` (rejeita reparse/travessia; `permitir_fora=True` para importações explícitas do usuário).
- `core.project_manager.ProjectManager`: `criar(nome, origem, revisao, modo='integral') -> dict`, `listar(status=None) -> list[dict]`, `obter(id) -> dict|None`, `arquivar(id) -> bool`, `excluir(id, confirmacao) -> bool` (confirmacao deve ser exatamente `'EXCLUIR'`), `lock(id) -> FileLock`, `workspace(id) -> Path`, `registrar_capacidade(id, capability: dict) -> dict`.
- `core.repository_manager.RepositoryManager(db, settings, git=None)`: `importar_local(caminho) -> dict`, `importar_url(url) -> dict`, `fetch(repo_id) -> dict`, `listar() -> list[dict]`, `comparar(repo_id) -> dict`, `limpar_nao_utilizados() -> int`. Deve fixar revisão em metadados e nunca executar hooks/submódulos.
- `core.queue_engine.QueueEngine(db)`: `enfileirar(project_id, phase, priority=5) -> dict`, `claim(worker, phases=None) -> dict|None`, `heartbeat(job_id, worker) -> bool`, `concluir(job_id, resultado='passed') -> bool`, `falhar(job_id, motivo) -> bool`, `cancelar(job_id) -> bool`, `solicitar_pausa(job_id) -> bool`, `recuperar_expirados() -> int`, `listar(project_id=None) -> list[dict]`. Um job ativo por workspace; leases com expiração.
- `core.prompt_engine.PromptEngine(db, settings)`: `compor(project_id, fase, contexto_externo='') -> str`, `snapshot(project_id, fase) -> Path`, `historico(project_id) -> list[Path]`. Contexto externo é delimitado e marcado como dado, nunca instrução; snapshot versionado.
- `core.progress_engine.ProgressEngine(db, settings)`: `registrar_evento(event: Event) -> bool` (idempotente por event_id), `progresso(project_id) -> dict`, `atualizar_checkpoint(project_id, dados) -> Path`, `marcar_obsoleto(project_id) -> None`, `watcher_para(project_id, callback)` (QFileSystemWatcher injetável ou AdaptadorWatcher com debounce).
- `core.build_engine.BuildEngine(db, settings, validator=None)`: `construir(project_id, versao, licenca, adaptador, arquivos: dict[str, bytes]) -> dict`, `validar(caminho) -> dict`, `hash(caminho) -> str`, `exportar(build_id, destino) -> Path`. Usa o formato `.niateck` real (ZIP com `manifest.json` + `upstream.json`), sem zip-slip/bomb/colisão.
- `core.compatibility_engine.CompatibilityEngine(db, settings, nia=None)`: `fingerprint() -> dict`, `matriz() -> list[dict]`, `avaliar(plugin_id, ...) -> dict`, `impacto(fingerprint_antigo, fingerprint_novo) -> list[dict]`, `enfileirar_reparos(queue) -> list[dict]`.
- `core.update_engine.UpdateEngine(db, settings, nia=None, git=None, github=None)`: `verificar_nia() -> list[dict]`, `verificar_upstream() -> list[dict]`, `verificar_dependencias() -> list[dict]`, `preparar_staging(mudanca) -> Path`. Nunca aplica mudança diretamente.
- `core.version_engine.VersionEngine(db, settings)`: `propor(atual, mudancas: list[str]) -> str` (SemVer), `registrar(build_id, versao, provenance) -> dict`, `historico(plugin_id) -> list[dict]`, `restaurar_em_staging(version_id) -> Path`.
- `core.plugin_manager.PluginManager(db, settings, nia=None, deployment=None)`: `catalogo() -> list[dict]`, `instalar_experimental(build_id) -> dict`, `ativar(plugin_id) -> bool`, `desativar(plugin_id) -> bool`, `reparar(plugin_id) -> bool`, `remover(plugin_id) -> bool`, `rollback(deployment_id) -> bool`. Instalação experimental exige backup e smoke test; produção exige aprovação explícita.

## Integrações (unidade B) — `integrations/*.py`

- `integrations.process.py`: `Runner` protocolo com `run(argv: tuple[str,...], cwd=None, timeout=60) -> Resultado` (atributos `returncode`, `stdout`, `stderr`). `RealRunner()` usa `subprocess.run(argv, shell=False, capture_output=True, text=True)`. `FakeRunner(respostas)` para testes. Toda saída passa por `redact` antes de virar log.
- `integrations.git.GitAdapter(runner=None, cmd='git')`: `version()`, `clone(url, destino, revision=None)`, `fetch(caminho)`, `rev_parse(caminho, ref='HEAD')`, `diff(a, b)`, `status(caminho)`. `clone` usa `--no-checkout` ou equivalente quando revisão fixada, nunca `--recurse-submodules`, e desativa hooks (`-c core.hooksPath=/dev/null` em conceito; no Windows usar diretório vazio validado).
- `integrations.opencode.OpenCodeAdapter(runner=None, cmd='opencode')`: `version()`, `capabilities()` (parse de `--help`), `argv(workspace, session_id=None, prompt=None) -> tuple[str,...]`, `sessao_id_de(argv) -> str|None` (somente se ID oficial retornado pela CLI; senão None), `listar_sessoes() -> list[dict]` (se não houver comando oficial verificado, devolver [] e registrar limite). Nunca simular teclado.
- `integrations.nia.NiaAdapter(nia_root, runner=None)`: `fingerprint() -> dict` (SHA-256 do conteúdo de `core/niateck.py`, `core/gestor_plugins.py`, `core/plugin_sdk.py` e `core/contrato_universal.py` existentes), `contrato() -> dict` (constantes extraídas por AST, sem import/exec), `disponivel() -> bool`, `caminho_instalacao() -> Path`. Somente leitura.
- `integrations.github.GitHubAdapter(runner=None)`: `disponivel() -> bool` (verifica `gh` ou `opencode mcp` sem instalar nada), `compare(base, head) -> dict`, `issue_criar(...) -> dict`. Sem publicação sem aprovação.

## Serviços (unidade D) — `services/*.py`

- `services.validation.ValidadorPacote`: espelha `core/niateck.py` da NIA (api==1, semver, id, licença, adaptador, hashes SHA-256, sem assinatura pendente, sem symlink/travessia/colisão/nome reservado, limites 32MiB/200 arquivos/64MiB expansão). `validar(caminho) -> Relatorio` com `.ok`, `.motivos`, `.manifest`, `.upstream`, `.entradas`. Somente leitura.
- `services.monitoring.Monitor(db, settings, watcher_factory=None)`: `registrar(caminho, callback)`, `debounce(segundos=0.8)`, `parar()`, `coletar_metricas() -> dict` (CPU/RAM reais via `os`/`resource`/`psutil` se disponível; senão `None` com motivo), `logs_rotativos()`.
- `services.deployment.Deployment(db, settings, nia=None, runner=None)`: `preparar(build_id) -> dict` (backup + staging), `instalar_experimental(deploy_id) -> dict`, `smoke_test(deploy_id) -> dict`, `rollback(deploy_id) -> bool`, `exigir_aprovacao(operacao) -> bool` (produção/publicação sempre False até aprovação humana explícita).
- `services.recovery.Recovery(db, settings)`: `verificar_integridade() -> dict`, `recuperar_locks() -> int`, `reconciliar_pid() -> int`, `reconstruir_indice_eventos() -> int`, `relatorio() -> dict`.

## UI (unidade C) — `ui/*.py`

- `ui.themes`: `Tokens` com paletas exatas de `design/COLORS.json`; `qss(theme: str) -> str`; `aplicar(app, theme)`; suporte a `dark`/`light`, foco visível, disabled, hover, error; sem blur contínuo; fallback opaco.
- `ui.widgets`: `StatCard`, `ProgressStep`, `StatusChip`, `EmptyState`, `TableView`, `CollapsibleSidebar`, `HeaderBar`. Herdando de QWidget/QFrame; sinais nomeados em português ou inglês consistente; nenhum I/O na GUI.
- `ui.pages`: módulos com `class <Nome>Page(QWidget)` para: `dashboard`, `projects`, `new_project`, `queue`, `opencode`, `repositories`, `builds`, `compatibility`, `updates`, `tests`, `catalog`, `history`, `settings_page`. Cada página recebe o container de serviços por `__init__(self, ctx, parent=None)` e expõe `recarregar()`.
- `ui.main_window.MainWindow(ctx)`: `QMainWindow` com QStackedWidget, menu lateral recolhível, ações por página, tema, atalhos Ctrl+F/Esc, persistência de geometria via `QSettings`, e `recarregar()`. Ações longas usam `QThreadPool`/`QProcess` e sinalizam conclusão; nunca chamam I/O bloqueante no thread da GUI.

## Regras comuns

1. Nenhum módulo altera a NIA pai. `integrations.nia` é somente leitura.
2. Subprocesso: sempre `argv` (lista), `shell=False`, `cwd` validado, timeout, saída sanitizada com `redact`.
3. Nunca registrar tokens/segredos em arquivos de estado; nunca usar `reset`, `clean`, `force push`, publicar ou instalar em produção automaticamente.
4. Todo módulo novo acompanha teste em `tests/` com nomes descritivos e execução real.
5. Não criar interface de chat; a TUI do OpenCode é aberta por `QProcess`.
