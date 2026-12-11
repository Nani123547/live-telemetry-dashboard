$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    if (-not (Test-Path ".venv/Scripts/python.exe")) {
        python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw "Python 3.12+ is required." }
    }
    $python = Join-Path $PSScriptRoot ".venv/Scripts/python.exe"
    & $python -c "import importlib.util, sys; sys.exit(not all(importlib.util.find_spec(name) for name in ('fastapi', 'uvicorn', 'websockets', 'pandas', 'numpy')))"
    if ($LASTEXITCODE -ne 0) {
        & $python -m pip install -r requirements.txt
        if ($LASTEXITCODE -ne 0) { throw "Setup failed. Connect to the internet for first-time setup." }
    }
    Write-Host "Open http://127.0.0.1:7860 (Ctrl+C to stop)"
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port 7860
} finally {
    Pop-Location
}
