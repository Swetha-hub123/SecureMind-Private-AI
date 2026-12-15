# Sets up SecureMind on first use, then starts it at http://localhost:8501
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$venv = ".\.venv\Scripts\python.exe"

if (-not (Test-Path $venv)) {
    $python = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
    if (-not (Test-Path $python)) { $python = "python" }
    & $python -m venv .venv
    & $venv -m pip install torch --index-url https://download.pytorch.org/whl/cpu
    & $venv -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "Installing packages failed." }
}
if (-not (Test-Path "models\all-MiniLM-L6-v2\model.safetensors")) {
    & $venv scripts\download_model.py
}
Write-Host "SecureMind is starting at http://localhost:8501 (Ctrl+C to stop)"
& $venv -m streamlit run app.py
