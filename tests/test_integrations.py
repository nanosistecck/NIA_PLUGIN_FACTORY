from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from core.security import SecurityError
from integrations.github import GitHubAdapter
from integrations.git import GitAdapter
from integrations.nia import NiaAdapter
from integrations.opencode import OpenCodeAdapter
from integrations.process import FakeRunner, RealRunner, Resultado


# Texto real obtido de ``opencode --help`` (v2.3.2) e ``opencode session --help``.
HELP_OPENCODE_REAL = """DESCRIPTION
  OpenCode command line interface

USAGE
  opencode <subcommand> [flags] [<directory>]

ARGUMENTS
  directory string    Directory to start OpenCode in (optional)

FLAGS
  --standalone            Run with a private server instead of the background service
  --server string         Connect to a server URL instead of the background service
  --auto                  Auto-approve permissions that are not explicitly denied
  --continue, -c          Continue the last session
  --session, -s string    Session ID to continue, or to create if it does not exist
  --prompt string         Prompt to use

GLOBAL FLAGS
  --help, -h                                                          Show help information
  --version, -v                                                       Show version information
  --completions <bash|zsh|fish|powershell|sh|pwsh>                    Print shell completion script
  --log-level <all|trace|debug|info|warn|warning|error|fatal|none>    Sets the minimum log level

SUBCOMMANDS
  upgrade, update    Upgrade OpenCode to the latest or a specific version
  mcp                Manage MCP (Model Context Protocol) servers
  session            Manage sessions
  run                Run OpenCode with a message
"""

HELP_SESSION_REAL = """DESCRIPTION
  Manage sessions

USAGE
  opencode session <subcommand> [flags]

GLOBAL FLAGS
  --help, -h       Show help information
  --version, -v    Show version information

SUBCOMMANDS
  list      List top-level sessions in the current project, newest first
  delete    Delete a session and its child sessions
  export    Export session data as JSON
"""

HELP_SESSION_LIST_REAL = """DESCRIPTION
  List top-level sessions in the current project, newest first

USAGE
  opencode session list [flags]

FLAGS
  --max-count, -n integer    Limit to N most recent sessions (default: 100)
  --format choice            Output format (choices: table, json)

GLOBAL FLAGS
  --help, -h       Show help information
"""

SESSOES_JSON = json.dumps([
    {"id": "ses_oficial", "title": "Demo", "updated": "2026-11-25T00:00:00Z"},
    {"id": "ses_outra", "title": "Outra", "updated": "2026-11-24T00:00:00Z"},
])


def help_sem_sessao() -> str:
    return "USAGE\n  opencode [flags] [<directory>]\nFLAGS\n  --prompt string  Prompt\n"


# ---------- Runner / FakeRunner ----------

def test_fake_runner_registra_chamada_e_reduz_saida():
    runner = FakeRunner({("--version",): "Bearer abcdef1234567890"})
    resultado = runner.run(("--version",), cwd=None, timeout=7)
    assert isinstance(resultado, Resultado)
    assert "abcdef1234567890" not in resultado.stdout
    assert "[REDACTED]" in resultado.stdout
    assert runner.chamadas[0]["argv"] == ("--version",)
    assert runner.chamadas[0]["timeout"] == 7


def test_fake_runner_tem_resposta_padrao():
    runner = FakeRunner()
    resultado = runner.run(("qualquer",))
    assert resultado.returncode == 0
    assert resultado.stdout == ""


def test_real_runner_usa_argv_sem_shell_e_cwd_validado(tmp_root, monkeypatch):
    capturado: dict[str, object] = {}

    def falso_run(argv, **kwargs):
        capturado.update(argv=argv, **kwargs)
        return subprocess.CompletedProcess(argv, 0, "token: supersecret123456", "")

    import integrations.process as modulo

    monkeypatch.setattr(modulo.shutil, "which", lambda cmd: cmd)
    monkeypatch.setattr(modulo.subprocess, "run", falso_run)
    runner = RealRunner()
    resultado = runner.run(("git", "--version"), cwd=tmp_root, timeout=11)

    assert capturado["argv"] == ("git", "--version")
    assert isinstance(capturado["argv"], tuple)
    assert capturado["shell"] is False
    assert capturado["capture_output"] is True
    assert capturado["text"] is True
    assert capturado["cwd"] == str(tmp_root)
    assert capturado["timeout"] == 11
    assert "supersecret123456" not in resultado.stdout
    assert "[REDACTED]" in resultado.stdout


def test_real_runner_rejeita_argv_com_nulo():
    with pytest.raises(SecurityError):
        RealRunner().run(("git", "abc\x00def"))


def test_real_runner_rejeita_cwd_fora_da_raiz(tmp_root):
    with pytest.raises(SecurityError):
        RealRunner().run(("git",), cwd=tmp_root / ".." / "fora")


def test_real_runner_timeout_devolve_124_sanitizado(monkeypatch):
    import integrations.process as modulo

    def estoura(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd=argv, timeout=1, output="Bearer abcdef1234567890")

    monkeypatch.setattr(modulo.subprocess, "run", estoura)
    resultado = RealRunner().run(("git",), timeout=1)
    assert resultado.returncode == 124
    assert "abcdef1234567890" not in (resultado.stdout + resultado.stderr)


# ---------- GitAdapter ----------

def test_clone_com_revisao_sem_submodulos_e_com_hooks_desativados(tmp_root):
    destino = tmp_root / "staging"
    destino.mkdir()
    hooks = tmp_root / "hooks"
    hooks.mkdir()
    runner = FakeRunner()
    adaptador = GitAdapter(runner=runner, hooks_dir=hooks)

    resultado = adaptador.clone("https://github.com/org/repo.git", destino, revision="abc123")

    assert resultado["ok"] is True
    primeiro = runner.chamadas[0]["argv"]
    assert primeiro[0] == "git"
    assert "clone" in primeiro
    assert "--no-checkout" in primeiro
    assert "--no-recurse-submodules" in primeiro
    assert "--recurse-submodules" not in primeiro
    assert any(p.startswith("core.hooksPath=") for p in primeiro)
    assert "https://github.com/org/repo.git" in primeiro
    checkout = runner.chamadas[1]["argv"]
    assert "checkout" in checkout and "--detach" in checkout and "abc123" in checkout
    assert not list(hooks.iterdir())


def test_clone_sem_revisao_nao_usa_no_checkout(tmp_root):
    destino = tmp_root / "repo"
    destino.mkdir()
    hooks = tmp_root / "hooks"
    hooks.mkdir()
    runner = FakeRunner()
    GitAdapter(runner=runner, hooks_dir=hooks).clone(
        "https://github.com/org/repo.git", destino)
    primeiro = runner.chamadas[0]["argv"]
    assert "--no-checkout" not in primeiro
    assert "--no-recurse-submodules" in primeiro


def test_clone_rejeita_url_com_credenciais(tmp_root):
    runner = FakeRunner()
    hooks = tmp_root / "hooks"
    hooks.mkdir()
    with pytest.raises(SecurityError):
        GitAdapter(runner=runner, hooks_dir=hooks).clone(
            "https://user:pass@github.com/org/repo.git", tmp_root)
    assert runner.chamadas == []


def test_git_fetch_rev_parse_diff_status_usam_apenas_argv(tmp_root):
    runner = FakeRunner({
        ("git", "-C", str(tmp_root), "rev-parse", "--verify", "HEAD"): "  abcdef1234567890  \n",
        ("git", "-C", str(tmp_root), "status", "--porcelain"): " M arquivo.py\n",
        ("git", "diff", "HEAD~1", "HEAD"): "diff --git a/arquivo.py b/arquivo.py\n",
    })
    adaptador = GitAdapter(runner=runner)

    adaptador.fetch(tmp_root)
    assert runner.chamadas[-1]["argv"] == ("git", "-C", str(tmp_root), "fetch", "--no-tags")

    assert adaptador.rev_parse(tmp_root) == "abcdef1234567890"
    assert runner.chamadas[-1]["argv"] == (
        "git", "-C", str(tmp_root), "rev-parse", "--verify", "HEAD")

    assert "arquivo.py" in adaptador.diff("HEAD~1", "HEAD")
    assert runner.chamadas[-1]["argv"] == ("git", "diff", "HEAD~1", "HEAD")

    status = adaptador.status(tmp_root)
    assert status["limpo"] is False
    assert runner.chamadas[-1]["argv"] == (
        "git", "-C", str(tmp_root), "status", "--porcelain")


def test_git_rev_parse_rejeita_ref_com_opcao(tmp_root):
    with pytest.raises(SecurityError):
        GitAdapter(runner=FakeRunner()).rev_parse(tmp_root, "--upload-pack=calculadora")
    with pytest.raises(SecurityError):
        GitAdapter(runner=FakeRunner()).diff("--help", "HEAD")


# ---------- OpenCodeAdapter ----------

def test_capabilities_faz_parse_do_help_real():
    runner = FakeRunner({("opencode", "--help"): HELP_OPENCODE_REAL})
    caps = OpenCodeAdapter(runner=runner).capabilities()
    assert "--session" in caps["flags"]
    assert "--continue" in caps["flags"]
    assert "--prompt" in caps["flags"]
    assert caps["aliases"].get("-s") == "--session"
    assert caps["aliases"].get("-c") == "--continue"
    assert "session" in caps["subcomandos"]
    assert "mcp" in caps["subcomandos"]
    assert "directory" in caps["argumentos"]


def test_argv_usa_apenas_flags_verificadas(tmp_root):
    adaptador = OpenCodeAdapter(runner=FakeRunner({("opencode", "--help"): HELP_OPENCODE_REAL}))
    argv = adaptador.argv(tmp_root, session_id="ses_oficial", prompt="Olá")
    assert argv == (
        "opencode", str(tmp_root), "--session", "ses_oficial", "--prompt", "Olá")
    assert all(isinstance(item, str) for item in argv)


def test_argv_recusa_flag_nao_verificada(tmp_root):
    adaptador = OpenCodeAdapter(runner=FakeRunner({("opencode", "--help"): help_sem_sessao()}))
    with pytest.raises(SecurityError):
        adaptador.argv(tmp_root, session_id="ses_oficial")


def test_argv_rejeita_workspace_inexistente_ou_symlink(tmp_root):
    adaptador = OpenCodeAdapter(runner=FakeRunner({("opencode", "--help"): HELP_OPENCODE_REAL}))
    with pytest.raises((SecurityError, ValueError)):
        adaptador.argv(tmp_root / "nao_existe")
    link = tmp_root / "link"
    link.symlink_to(tmp_root, target_is_directory=True)
    with pytest.raises(SecurityError):
        adaptador.argv(link)


def test_sessao_id_de_exige_id_oficial_da_cli(tmp_root):
    runner = FakeRunner({
        ("opencode", "--help"): HELP_OPENCODE_REAL,
        ("opencode", "session", "--help"): HELP_SESSION_REAL,
        ("opencode", "session", "list", "--help"): HELP_SESSION_LIST_REAL,
        ("opencode", "session", "list", "--format", "json"): SESSOES_JSON,
    })
    adaptador = OpenCodeAdapter(runner=runner)
    sessoes = adaptador.listar_sessoes()
    assert [s["id"] for s in sessoes] == ["ses_oficial", "ses_outra"]
    assert adaptador.sessao_id_de(("opencode", "--session", "ses_oficial")) == "ses_oficial"
    assert adaptador.sessao_id_de(("opencode", "-s", "ses_oficial")) == "ses_oficial"
    assert adaptador.sessao_id_de(("opencode", "--session", "inventado")) is None
    assert adaptador.sessao_id_de(("opencode", "--continue")) is None


def test_listar_sessoes_sem_comando_oficial_devolve_vazio_e_registra_limite():
    runner = FakeRunner({("opencode", "--help"): help_sem_sessao()})
    adaptador = OpenCodeAdapter(runner=runner)
    assert adaptador.listar_sessoes() == []
    assert adaptador.ultimo_limite
    assert runner.chamadas[-1]["argv"] == ("opencode", "--help")


# ---------- NiaAdapter (somente leitura) ----------

def _criar_nia_falsa(tmp_root: Path, *, completa: bool = True) -> Path:
    core = tmp_root / "core"
    core.mkdir(parents=True)
    if completa:
        (core / "niateck.py").write_text("LIMITE_BYTES = 32 * 1024 * 1024\n", encoding="utf-8")
        (core / "plugin_sdk.py").write_text("API = 1\nVERSAO = '1.0.0'\n", encoding="utf-8")
        (core / "gestor_plugins.py").write_text("NOME = 'gestor'\n", encoding="utf-8")
        (core / "contrato_universal.py").write_text(
            "TIPOS_ESQUEMA = frozenset(('STRING', 'BOOLEAN'))\n", encoding="utf-8")
    return tmp_root


def test_fingerprint_sha256_estavel(tmp_root):
    raiz = _criar_nia_falsa(tmp_root / "nia")
    raiz.parent.mkdir(parents=True, exist_ok=True)
    adaptador = NiaAdapter(raiz)
    fp1 = adaptador.fingerprint()
    fp2 = adaptador.fingerprint()
    assert fp1 == fp2
    assert list(fp1["arquivos"]) == sorted(fp1["arquivos"])
    conteudo = (raiz / "core" / "niateck.py").read_bytes()
    assert fp1["arquivos"]["niateck.py"] == hashlib.sha256(conteudo).hexdigest()
    assert len(fp1["sha256"]) == 64


def test_fingerprint_com_arquivos_ausentes(tmp_root):
    raiz = tmp_root / "nia"
    core = raiz / "core"
    core.mkdir(parents=True)
    (core / "niateck.py").write_text("API = 1\n", encoding="utf-8")
    adaptador = NiaAdapter(raiz)
    assert adaptador.disponivel() is True
    assert list(adaptador.fingerprint()["arquivos"]) == ["niateck.py"]
    assert adaptador.caminho_instalacao() == raiz.resolve()


def test_contrato_por_ast_sem_executar_codigo(tmp_root):
    raiz = tmp_root / "nia"
    core = raiz / "core"
    core.mkdir(parents=True)
    sentinela = tmp_root / "SENTINELA"
    (core / "contrato_universal.py").write_text(
        "TIPOS_ESQUEMA = frozenset(('STRING', 'BOOLEAN'))\n"
        "LIMITE = 32 * 1024 * 1024\n"
        f"__import__('pathlib').Path({str(sentinela)!r}).write_text('executado')\n",
        encoding="utf-8")
    (core / "plugin_sdk.py").write_text("API = 1\nMETODOS = ('initialize', 'execute')\n",
                                        encoding="utf-8")

    contrato = NiaAdapter(raiz).contrato()

    assert contrato["constantes"]["API"] == 1
    assert contrato["constantes"]["LIMITE"] == 32 * 1024 * 1024
    assert "STRING" in contrato["constantes"]["TIPOS_ESQUEMA"]
    assert contrato["constantes"]["METODOS"] == ["initialize", "execute"]
    assert not sentinela.exists()


def test_nia_indisponivel_sem_arquivos(tmp_root):
    adaptador = NiaAdapter(tmp_root / "vazio")
    assert adaptador.disponivel() is False
    assert adaptador.fingerprint()["arquivos"] == {}
    assert adaptador.contrato()["constantes"] == {}


# ---------- GitHubAdapter ----------

def test_github_disponivel_quando_gh_responde():
    assert GitHubAdapter(runner=FakeRunner({("gh", "--version"): "gh version 2.60"})).disponivel() is True
    runner = FakeRunner({("gh", "--version"): Resultado(127, "", "gh: not found")})
    assert GitHubAdapter(runner=runner).disponivel() is False


def test_issue_criar_exige_aprovacao_explicita():
    runner = FakeRunner({("gh", "--version"): "gh version 2.60"})
    resultado = GitHubAdapter(runner=runner).issue_criar("Título", "Corpo")
    assert resultado["ok"] is False
    assert "aprova" in resultado["motivo"].lower()
    assert runner.chamadas == []


def test_issue_criar_aprovado_usa_argv_sem_shell():
    runner = FakeRunner({
        ("gh", "--version"): "gh version 2.60",
        ("gh", "issue", "create"): "https://github.com/org/repo/issues/1",
    })
    resultado = GitHubAdapter(runner=runner).issue_criar(
        "Título", "Corpo", aprovado=True, repo="org/repo")
    assert resultado["ok"] is True
    argv = runner.chamadas[-1]["argv"]
    assert argv == ("gh", "issue", "create", "--title", "Título", "--body", "Corpo",
                    "--repo", "org/repo")


def test_compare_sem_gh_nao_chama_api():
    runner = FakeRunner({("gh", "--version"): Resultado(127, "", "not found")})
    resultado = GitHubAdapter(runner=runner).compare("main", "feature")
    assert resultado["ok"] is False
    assert all("api" not in c["argv"] for c in runner.chamadas)


def test_compare_valida_base_e_head():
    adaptador = GitHubAdapter(runner=FakeRunner({("gh", "--version"): "gh version 2.60"}))
    with pytest.raises(SecurityError):
        adaptador.compare("main/../../segredo", "feature")
