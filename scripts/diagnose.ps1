# Diagnóstico somente leitura do ambiente e da integração com a NIA.
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$python = Join-Path $raiz '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }
Push-Location $raiz
try { & $python -m app.main --diagnose; $codigo = $LASTEXITCODE }
finally { Pop-Location }
exit $codigo
