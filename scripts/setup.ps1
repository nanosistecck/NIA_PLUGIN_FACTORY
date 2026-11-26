# Prepara o ambiente da Factory (idempotente). Instala somente deps declaradas no pyproject.
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $raiz '.venv'
$python = Join-Path $venv 'Scripts\python.exe'

function Invoke-Native([string]$comando, [string[]]$argumentos) {
    & $comando @argumentos
    if ($LASTEXITCODE -ne 0) {
        throw "Falha (código $LASTEXITCODE): $comando $($argumentos -join ' ')"
    }
}

$uv = Get-Command uv -ErrorAction SilentlyContinue
if (-not $uv) { throw 'uv não encontrado no PATH. Instale o uv antes de continuar.' }

# Versão detectada na auditoria (fase 01). Não instalar Python automaticamente.
$versao = (& python --version 2>&1).ToString()
if ($versao -match '(\d+)\.(\d+)') { $py = "$($Matches[1]).$($Matches[2])" } else { $py = '3.15' }

if (-not (Test-Path $python)) {
    Invoke-Native $uv.Source @('venv', '--python', $py, $venv)
}
if (-not (Test-Path $python)) { throw "Venv não criado em $venv" }

Invoke-Native $uv.Source @('pip', 'install', '--python', $python, '-e', "$raiz[test]")
Invoke-Native $python @('-c', 'import PyQt6, pydantic, pytest')

Write-Host "Ambiente pronto: $python"
& $python --version
