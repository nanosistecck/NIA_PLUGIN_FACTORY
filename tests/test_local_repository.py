from __future__ import annotations

import subprocess

from app.config import Settings
from core.repository_manager import RepositoryManager


def _git(args: list[str], cwd) -> None:
    subprocess.run(["git", *args], cwd=str(cwd), check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def test_importar_repositorio_local_real_com_revisao_fixada(tmp_root):
    origem = tmp_root / "origem_local"
    origem.mkdir()
    (origem / "adapter.py").write_text("def executar(): return 1\n", encoding="utf-8")
    _git(["init", "-b", "main", str(origem)], tmp_root)
    _git(["-C", str(origem), "add", "."], tmp_root)
    _git(["-C", str(origem), "-c", "user.name=Teste", "-c", "user.email=t@local",
          "commit", "-m", "inicial"], tmp_root)

    settings = Settings(tmp_root)
    settings.preparar_diretorios()
    banco = settings.banco()
    manager = RepositoryManager(banco, settings)

    primeiro = manager.importar_local(origem)
    assert len(primeiro["revisao"]) == 64
    staging = settings.repositories_dir / primeiro["id"] / "staging"
    assert (staging / "adapter.py").is_file()

    # Nova alteração na origem não muda a revisão fixada do registro.
    (origem / "adapter.py").write_text("def executar(): return 2\n", encoding="utf-8")
    segundo = manager.importar_local(origem)
    assert segundo["id"] != primeiro["id"]
    assert segundo["revisao"] != primeiro["revisao"]
    # A revisão fixada do primeiro registro permanece imutável.
    assert banco.get("repositories", primeiro["id"])["revisao"] == primeiro["revisao"]
    banco.close()
