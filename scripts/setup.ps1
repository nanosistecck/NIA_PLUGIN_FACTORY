# Prepara o ambiente da Factory (idempotente). Não instala ferramentas desconhecidas.
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $raiz '.venv'
$python = Join-Path $venv 'Scripts\python.exe'

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw 'uv não encontrado no PATH. Instale o uv antes de continuar.'
}
if (-not (Test-Path $python)) {
    uv venv $venv
}
& $python -m pip install --upgrade pip --quiet
& $python -m pip install -e "$raiz[test]"
Write-Host "Ambiente pronto: $python"
& $python --version
