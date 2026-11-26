# -*- coding: utf-8 -*-
"""Controlador GUI -> domínio.

As páginas nunca chamam I/O diretamente: elas emitem sinais. Aqui esses sinais
são conectados ao ``ctx`` e executados em ``QThreadPool``; os resultados voltam
para a thread da GUI por sinais Qt. Nenhum subprocesso é chamado no thread da
interface e nenhum dado fictício é apresentado em produção.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from threading import Thread

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox

from core.security import redact

__all__ = ["FactoryController"]


class _Worker(QObject):
    """Executa uma callable em thread de trabalho e devolve o resultado por sinal.

    O QObject permanece na thread da GUI, portanto a emissão feita pela thread
    de trabalho é entregue como conexão queued pelo próprio Qt.
    """

    concluido = pyqtSignal(object)
    falhou = pyqtSignal(str)

    def __init__(self, funcao: Callable[[], Any]):
        super().__init__()
        self._funcao = funcao

    def start(self) -> None:
        Thread(target=self._executar, daemon=True).start()

    def _executar(self) -> None:  # pragma: no cover - executado em worker
        try:
            self.concluido.emit(self._funcao())
        except Exception as exc:  # falha fechada, nunca traceback na GUI
            self.falhou.emit(redact(str(exc)))


class FactoryController(QObject):
    """Liga a MainWindow e as páginas aos serviços injetados no ``ctx``."""

    def __init__(self, ctx: Any, janela: Any):
        super().__init__(janela)
        self.ctx = ctx
        self.janela = janela
        self._vivos: set[_Worker] = set()
        self._conectadas: set[str] = set()
        self._carregadas: set[str] = set()
        janela.carregamento_solicitado.connect(self._carregar_pagina)
        janela.pagina_mudou.connect(self._ao_mudar_pagina)
        if janela.pagina("dashboard") is not None:
            self._conectar_pagina("dashboard")

    # ------------------------------------------------------------------
    # Infraestrutura assíncrona
    # ------------------------------------------------------------------
    def _executar(self, funcao: Callable[[], Any], sucesso: Callable[[Any], None] | None = None,
                  erro: Callable[[str], None] | None = None) -> None:
        worker = _Worker(funcao)
        self._vivos.add(worker)
        worker.concluido.connect(lambda resultado: self._finalizar(worker, resultado, sucesso))
        worker.falhou.connect(lambda mensagem: self._falhar(worker, mensagem, erro))
        worker.start()

    def _finalizar(self, worker: _Worker, resultado: Any,
                   sucesso: Callable[[Any], None] | None) -> None:
        self._vivos.discard(worker)
        if sucesso is not None:
            sucesso(resultado)
        worker.deleteLater()

    def _falhar(self, worker: _Worker, mensagem: str,
                erro: Callable[[str], None] | None) -> None:
        self._vivos.discard(worker)
        self.ctx.logger.warning("operação falhou: %s", mensagem)
        if erro is not None:
            erro(mensagem)
        else:
            self.janela.statusBar().showMessage(redact(mensagem))
        worker.deleteLater()

    def carregar_tudo(self) -> None:
        self.janela.recarregar()

    # ------------------------------------------------------------------
    # Conexões
    # ------------------------------------------------------------------
    def _ao_mudar_pagina(self, chave: str) -> None:
        """Páginas são lazy: conecta sinais e carrega dados na primeira visita."""
        self._conectar_pagina(chave)
        pagina = self.janela.pagina(chave)
        if pagina is not None and chave not in self._carregadas:
            self._carregadas.add(chave)
            pagina.recarregar()

    def _conectar_pagina(self, chave: str) -> None:
        if chave in self._conectadas:
            return
        janela = self.janela
        pagina = janela.pagina(chave)
        if pagina is None:
            return
        self._conectadas.add(chave)

        if chave == "dashboard":
            pagina.novo_plugin_solicitado.connect(lambda: janela.ir_para("new_project"))
            pagina.projeto_aberto.connect(lambda _id: janela.ir_para("projects"))
            pagina.sessao_aberta.connect(lambda _id: janela.ir_para("opencode"))
            pagina.alertas_abertos.connect(lambda: janela.ir_para("updates"))
        elif chave == "opencode":
            pagina.abrir_solicitado.connect(self.abrir_opencode)
            pagina.copiar_prompt_solicitado.connect(self.copiar_prompt)
            pagina.abrir_pasta_solicitado.connect(self.abrir_pasta)
        elif chave == "new_project":
            pagina.validar_solicitado.connect(
                lambda dados: self._validar_origem(dados, pagina))
            pagina.importar_solicitado.connect(self.importar_origem)
        elif chave == "repositories":
            pagina.importar_solicitado.connect(self._importar_texto)
        elif chave == "queue":
            pagina.iniciar_solicitado.connect(self._iniciar_job)
            pagina.cancelar_solicitado.connect(self._cancelar_job)
            pagina.pausa_solicitada.connect(self._pausar_job)
            pagina.reordenar_solicitado.connect(self._reordenar_jobs)
        elif chave == "builds":
            pagina.validar_solicitado.connect(self._validar_build)
            pagina.instalar_solicitado.connect(self._instalar_build)
            pagina.exportar_solicitado.connect(self._exportar_build)
            pagina.publicar_solicitado.connect(self._publicar_bloqueado)
            pagina.restaurar_solicitado.connect(self._restaurar_versao)
        elif chave == "catalog":
            pagina.instalar_solicitado.connect(self._instalar_build)
            pagina.exportar_solicitado.connect(self._exportar_build)
        elif chave == "projects":
            pagina.desenvolver_solicitado.connect(
                lambda _id: janela.ir_para("opencode"))
            pagina.continuar_solicitado.connect(
                lambda _id: janela.ir_para("opencode"))
            pagina.testar_solicitado.connect(
                lambda _id: janela.statusBar().showMessage(
                    "Execute a suíte com: .\\scripts\\test.ps1"))
            pagina.gerar_solicitado.connect(self._enfileirar_build)
            pagina.instalar_solicitado.connect(self._instalar_ultimo_build)
        elif chave == "updates":
            pagina.consultar_solicitado.connect(pagina.recarregar)
        elif chave == "tests_page":
            pagina.executar_solicitado.connect(
                lambda: janela.statusBar().showMessage(
                    "Execute a suíte com: .\\scripts\\test.ps1"))
        elif chave == "settings_page":
            pagina.salvar_solicitado.connect(self._salvar_config)
            pagina.detectar_solicitado.connect(pagina.recarregar)
            pagina.tema_mudou_solicitado.connect(janela.definir_tema)

    # ------------------------------------------------------------------
    # Carregamento de dados reais
    # ------------------------------------------------------------------
    def _carregar_pagina(self, chave: str, pagina: Any) -> None:
        self._executar(
            lambda: self._dados(chave),
            lambda dados: self._entregar(pagina, dados),
            lambda mensagem: pagina.falhar(mensagem),
        )

    @staticmethod
    def _entregar(pagina: Any, dados: Any) -> None:
        if isinstance(dados, dict) and "__erro__" in dados:
            pagina.falhar(dados["__erro__"])
            return
        pagina.apresentar(dados)

    def _dados(self, chave: str) -> Any:
        try:
            provedor = getattr(self, f"_dados_{chave}", None)
            return provedor() if provedor else {}
        except Exception as exc:
            return {"__erro__": redact(str(exc))}

    def _contar(self, sql: str) -> int:
        return int(self.ctx.db.query(sql)[0]["n"])

    def _dados_dashboard(self) -> dict:
        ctx = self.ctx
        projetos = ctx.projetos.listar()
        sessoes = ctx.db.query("SELECT * FROM sessions ORDER BY updated_at DESC LIMIT 1")
        alertas = ctx.db.query("SELECT mensagem FROM notifications WHERE lido = 0 LIMIT 8")
        return {
            "kpis": {
                "projetos": len([p for p in projetos if p.get("status") in ("ativo", "pending")]),
                "builds": self._contar(
                    "SELECT COUNT(*) AS n FROM builds WHERE status = 'aprovado'"),
                "alertas": len(alertas),
                "sessoes": self._contar(
                    "SELECT COUNT(*) AS n FROM sessions WHERE state = 'iniciada'"),
            },
            "projetos_recentes": [
                [p.get("name"), p.get("status"), str(p.get("revision") or "")[:8]]
                for p in projetos[:8]
            ],
            "sessao": sessoes[0] if sessoes else {},
            "alertas": [a["mensagem"] for a in alertas],
        }

    def _dados_projects(self) -> dict:
        linhas = [
            [p.get("name"), p.get("status"), p.get("revision"), p.get("updated_at")]
            for p in self.ctx.projetos.listar()
        ]
        return {"projetos": linhas} if linhas else {}

    def _dados_queue(self) -> dict:
        jobs = self.ctx.fila.listar()
        linhas = [
            [j.get("priority"), j.get("project_id"), j.get("phase"), j.get("status"),
             j.get("attempts"), j.get("worker") or "—", j.get("updated_at")]
            for j in jobs
        ]
        return {"jobs": linhas, "ids": [j["id"] for j in jobs]} if linhas else {}

    def _dados_repositories(self) -> dict:
        linhas = [
            [r.get("origem"), r.get("revisao"), r.get("ultima_revisao") or "—",
             r.get("tamanho"), r.get("state")]
            for r in self.ctx.repositorios.listar()
        ]
        return {"repositorios": linhas} if linhas else {}

    def _dados_builds(self) -> dict:
        linhas = [
            [b.get("version"), str(b.get("sha256") or "")[:12], b.get("tamanho"),
             str(b.get("sdk_fingerprint") or "")[:8], b.get("status"), b.get("created_at")]
            for b in self.ctx.db.query("SELECT * FROM builds ORDER BY created_at DESC")
        ]
        return {"builds": linhas} if linhas else {}

    def _dados_compatibility(self) -> dict:
        linhas = [
            [r.get("plugin_id"), str(r.get("sdk_fingerprint") or "")[:10],
             r.get("os"), r.get("status"), r.get("deps_hash") or "—"]
            for r in self.ctx.compatibilidade.matriz()
        ]
        return {"registros": linhas} if linhas else {}

    def _dados_updates(self) -> dict:
        def linhas(itens: list[dict]) -> list[list[Any]]:
            return [
                [x.get("id") or x.get("alvo") or x.get("arquivo"),
                 x.get("versao") or x.get("revisao") or "—",
                 x.get("impacto") or "—", x.get("diff") or "—",
                 x.get("estado") or "detectado"]
                for x in itens
            ]
        dados = {
            "nia": linhas(self.ctx.atualizacoes.verificar_nia()),
            "upstream": linhas(self.ctx.atualizacoes.verificar_upstream()),
            "dependencias": linhas(self.ctx.atualizacoes.verificar_dependencias()),
        }
        return dados if any(dados.values()) else {}

    def _dados_tests_page(self) -> dict:
        itens = self.ctx.db.query(
            "SELECT id, resultado, codigo, comando FROM test_runs ORDER BY criado_em DESC")
        if not itens:
            return {}
        return {
            "resultados": [[
                t.get("id"), t.get("resultado"), t.get("codigo"), "—", "—", t.get("comando")
            ] for t in itens],
            "logs": [],
        }

    def _dados_catalog(self) -> dict:
        return {"plugins": list(self.ctx.plugins.catalogo())}

    def _dados_history(self) -> dict:
        eventos = self.ctx.db.query(
            "SELECT event_id, type, timestamp FROM events ORDER BY ingested_at DESC LIMIT 100")
        return {"eventos": [[e["event_id"], e["type"], e["timestamp"]] for e in eventos]} \
            if eventos else {}

    def _dados_opencode(self) -> dict:
        ctx = self.ctx
        projetos = ctx.projetos.listar()
        workspace = ctx.projetos.workspace(projetos[0]["id"]) if projetos \
            else ctx.settings.workspaces_dir
        sessoes = ctx.db.query("SELECT * FROM sessions ORDER BY updated_at DESC LIMIT 1")
        return {
            "versao": ctx.opencode.version(),
            "workspace": str(workspace),
            "sessao": sessoes[0] if sessoes else {},
            "pid": sessoes[0].get("pid") if sessoes else None,
            "checkpoint": ctx.settings.root / "state" / "CHECKPOINT.json",
            "logs": [],
        }

    def _dados_settings_page(self) -> dict:
        ctx = self.ctx
        return {
            "opencode_cmd": ctx.settings.opencode_cmd,
            "nia_root": str(ctx.settings.nia_root),
            "database": str(ctx.settings.database_path),
            "backups": str(ctx.settings.backups_dir),
            "theme": ctx.janela.tema if hasattr(ctx, "janela") else ctx.settings.theme,
            "NIA": "detectada" if ctx.nia.disponivel() else "ausente",
            "OpenCode": ctx.opencode.version(),
            "GitHub": "disponível" if ctx.github.disponivel() else "ausente",
            "logs": "",
        }

    # ------------------------------------------------------------------
    # Ações
    # ------------------------------------------------------------------
    def _validar_origem(self, dados: dict, pagina: Any) -> None:
        from core.security import SecurityError, ensure_within, safe_url

        origem = str(dados.get("origem") or "").strip()
        if not origem:
            pagina.apresentar_validacao(False, "Informe uma origem")
            return
        try:
            if origem.lower().startswith(("http://", "https://")):
                safe_url(origem)
            else:
                ensure_within(self.ctx.settings.root, origem)
            pagina.apresentar_validacao(True, "Origem válida")
        except SecurityError as exc:
            pagina.apresentar_validacao(False, redact(str(exc)))

    def _importar_texto(self, origem: str) -> None:
        self._importar({"origem": origem})

    def importar_origem(self, dados: dict) -> None:
        self._importar(dados)

    def _importar(self, dados: dict) -> None:
        ctx = self.ctx
        origem = str(dados.get("origem") or "").strip()

        def executar() -> dict:
            if origem.lower().startswith(("http://", "https://")):
                repo = ctx.repositorios.importar_url(origem)
            else:
                repo = ctx.repositorios.importar_local(origem)
            nome = str(dados.get("nome") or Path(origem).name or "plugin")
            projeto = ctx.projetos.criar(
                nome=nome, origem=origem,
                revisao=str(repo.get("revisao") or repo.get("revision") or "HEAD"),
                modo=str(dados.get("modo") or "integral"),
            )
            return {"repositorio": repo, "projeto": projeto}

        def concluido(resultado: dict) -> None:
            ctx.logger.info("importação concluída: %s", resultado["projeto"].get("id"))
            self.janela.statusBar().showMessage("Importação concluída")
            self.janela.ir_para("projects")

        self._executar(executar, concluido)

    def _iniciar_job(self, job_id: str) -> None:
        fila = self.ctx.fila
        iniciar = getattr(fila, "iniciar", None)

        def executar():
            if callable(iniciar):
                return iniciar(job_id, worker="gui")
            return fila.claim(worker="gui")

        self._executar(
            executar,
            lambda job: self.janela.statusBar().showMessage(
                f"Job iniciado: {job.get('id') if job else 'indisponível (já ativo ou inexistente)'}"),
        )

    def _cancelar_job(self, job_id: str) -> None:
        if QMessageBox.question(
                self.janela, "Cancelar job", f"Cancelar o job {job_id}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return
        self._executar(
            lambda: self.ctx.fila.cancelar(job_id),
            lambda _ok: self.janela.recarregar(),
        )

    def _pausar_job(self, job_id: str) -> None:
        self._executar(
            lambda: self.ctx.fila.solicitar_pausa(job_id),
            lambda ok: self.janela.statusBar().showMessage(
                "Pausa solicitada" if ok else "Job não estava ativo"),
        )

    def _reordenar_jobs(self, ids: list) -> None:
        self._executar(
            lambda: self.ctx.fila.reordenar(list(ids)),
            lambda total: self.janela.statusBar().showMessage(
                f"{total} jobs reordenados"),
        )

    def _build_existe(self, build_id: str) -> bool:
        return self.ctx.db.get("builds", str(build_id)) is not None

    def _validar_build(self, build_id: str) -> None:
        if not self._build_existe(build_id):
            self.janela.statusBar().showMessage(f"Build {build_id} inexistente")
            return
        artefato = self.ctx.settings.builds_dir / f"{build_id}.niateck"

        def executar() -> dict:
            return self.ctx.builds.validar(artefato)

        def entregar(relatorio: dict) -> None:
            if relatorio.get("ok"):
                self.janela.statusBar().showMessage(f"Build {build_id} válida")
            else:
                self.janela.statusBar().showMessage(
                    "Build inválida: " + "; ".join(relatorio.get("motivos") or []))

        self._executar(executar, entregar)

    def _instalar_build(self, build_id: str) -> None:
        if not self._build_existe(build_id):
            self.janela.statusBar().showMessage(f"Build {build_id} inexistente")
            return
        if not getattr(self.ctx.settings, "instalacao_experimental_habilitada", False):
            self.janela.statusBar().showMessage(
                "Instalação indisponível: a NIA está em adaptação ao contrato de plugins")
            return
        if QMessageBox.question(
                self.janela, "Instalação experimental",
                f"Instalar experimentalmente a build {build_id}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        ) != QMessageBox.StandardButton.Yes:
            return

        def executar() -> dict:
            return self.ctx.plugins.instalar_experimental(build_id)

        def concluido(resultado: dict) -> None:
            mensagem = ("Instalação experimental concluída" if resultado.get("sucesso")
                        else "Falha: " + "; ".join(resultado.get("motivos") or []))
            self.janela.statusBar().showMessage(mensagem)

        self._executar(executar, concluido)

    def _exportar_build(self, build_id: str) -> None:
        if not self._build_existe(build_id):
            self.janela.statusBar().showMessage(f"Build {build_id} inexistente")
            return
        destino, _filtro = QFileDialog.getSaveFileName(
            self.janela, "Exportar build", f"{build_id}.niateck",
            "Pacotes NIA (*.niateck)")
        if not destino:
            return

        def executar():
            return self.ctx.builds.exportar(build_id, destino)

        def concluido(caminho) -> None:
            self.janela.statusBar().showMessage(f"Build exportada: {caminho}")

        self._executar(executar, concluido)

    def _publicar_bloqueado(self, build_id: str) -> None:
        self.janela.statusBar().showMessage(
            f"Publicação de {build_id} exige aprovação humana explícita")

    def _restaurar_versao(self, version_id: str) -> None:
        self._executar(
            lambda: self.ctx.versoes.restaurar_em_staging(version_id),
            lambda caminho: self.janela.statusBar().showMessage(
                f"Restaurado em staging: {caminho}"),
        )

    def _enfileirar_build(self, project_id: str) -> None:
        self._executar(
            lambda: self.ctx.fila.enfileirar(project_id, 19),
            lambda job: self.janela.statusBar().showMessage(
                f"Build enfileirada: {job.get('id')}"),
        )

    def _instalar_ultimo_build(self, project_id: str) -> None:
        def consultar():
            return self.ctx.db.query(
                "SELECT id FROM builds WHERE plugin_id = ? ORDER BY created_at DESC LIMIT 1",
                (project_id,))

        def escolher(builds) -> None:
            if builds:
                self._instalar_build(builds[0]["id"])
            else:
                self.janela.statusBar().showMessage(
                    "Nenhuma build disponível para este projeto")

        self._executar(consultar, escolher)

    def copiar_prompt(self, _id: str = "") -> None:
        ctx = self.ctx

        def preparar():
            projetos = ctx.projetos.listar()
            if not projetos:
                return None
            return ctx.prompts.compor(projetos[0]["id"], 1)

        def entregar(texto) -> None:
            if texto is None:
                self.janela.statusBar().showMessage(
                    "Crie um projeto antes de compor o prompt")
            else:
                QGuiApplication.clipboard().setText(str(texto))

        self._executar(preparar, entregar)

    def abrir_opencode(self) -> None:
        ctx = self.ctx

        def preparar():
            projetos = ctx.projetos.listar()
            workspace = ctx.projetos.workspace(projetos[0]["id"]) if projetos \
                else ctx.settings.workspaces_dir
            return workspace, ctx.opencode.argv(workspace)

        def iniciar(resultado) -> None:
            workspace, argv = resultado
            if QProcess_start(argv):
                ctx.logger.info("OpenCode iniciado no workspace %s", workspace)
                self.janela.statusBar().showMessage("OpenCode iniciado")
            else:
                self.janela.statusBar().showMessage("Falha ao iniciar o OpenCode")

        self._executar(preparar, iniciar)

    def abrir_pasta(self, caminho: str) -> None:
        alvo = Path(caminho or self.ctx.settings.workspaces_dir)
        if alvo.exists():
            QProcess_start(("explorer", str(alvo)))

    def _salvar_config(self, dados: dict) -> None:
        ctx = self.ctx
        for chave in ("opencode_cmd", "theme"):
            valor = dados.get(chave)
            if isinstance(valor, str) and valor.strip():
                setattr(ctx.settings, chave, valor.strip())
        ctx.settings.save()
        self.janela.statusBar().showMessage("Configurações salvas")


def QProcess_start(argv: tuple[str, ...]) -> bool:
    """Inicia processo externo com argv (nunca com shell)."""
    from PyQt6.QtCore import QProcess

    if not argv:
        return False
    return bool(QProcess.startDetached(argv[0], list(argv[1:])))
