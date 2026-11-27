# Script de inicio local para demostración en vivo (EP3 - ITY1102)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    throw "No se encontro .venv. Ejecuta: python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt"
}

$env:DISABLE_EXTERNAL_BACKENDS = "true"
$env:INFERENCE_BACKEND = "model_serving"
$env:MODEL_SERVING_URL = "http://127.0.0.1:8081"
$env:INFERENCE_TIMEOUT_MS = "250"
$env:API_BASE_URL = "http://127.0.0.1:8080"

Write-Host "[1/3] Iniciando model-serving en http://127.0.0.1:8081 ..." -ForegroundColor Cyan
$p1 = Start-Process -FilePath $Py -ArgumentList "-m","uvicorn","services.model_serving.main:app","--host","127.0.0.1","--port","8081" -PassThru

Write-Host "[2/3] Iniciando recommendation-api (Swagger /docs) en http://127.0.0.1:8080 ..." -ForegroundColor Cyan
$p2 = Start-Process -FilePath $Py -ArgumentList "-m","uvicorn","services.recommendation_api.main:app","--host","127.0.0.1","--port","8080" -PassThru

Write-Host "[3/3] Iniciando Dashboard Streamlit en http://127.0.0.1:8501 ..." -ForegroundColor Cyan
$p3 = Start-Process -FilePath $Py -ArgumentList "-m","streamlit","run","dashboard/app.py","--server.port","8501","--server.address","127.0.0.1","--server.headless","true" -PassThru

Write-Host ""
Write-Host "Sistema levantado! URLs funcionales:" -ForegroundColor Green
Write-Host "  - Dashboard Interactivo: http://127.0.0.1:8501"
Write-Host "  - Swagger / OpenAPI:     http://127.0.0.1:8080/docs"
Write-Host "  - Model Serving Health:  http://127.0.0.1:8081/healthz"
Write-Host "  - Metricas Live JSON:    http://127.0.0.1:8080/v1/metrics"
Write-Host ""
Write-Host "Presiona ENTER para detener todos los servicios..." -ForegroundColor Yellow
Read-Host | Out-Null
Stop-Process -Id $p1.Id, $p2.Id, $p3.Id -Force -ErrorAction SilentlyContinue
