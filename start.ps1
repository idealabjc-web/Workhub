Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "  Starting Workhub / LOTUS HR Portal     " -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan

$root = $PSScriptRoot

# 1. Start FastAPI Backend in a separate window
Write-Host "[1/2] Starting FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Yellow
$backendCmd = "cd '$root\backend'; & '.\venv\Scripts\python.exe' -m uvicorn app.main:app --reload --port 8000"
Start-Process powershell.exe -ArgumentList "-NoExit", "-Command", $backendCmd

# 2. Start Vite Frontend in a separate window
Write-Host "[2/2] Starting React Frontend on http://localhost:5173 ..." -ForegroundColor Yellow
$frontendCmd = "cd '$root\frontend'; npm run dev"
Start-Process powershell.exe -ArgumentList "-NoExit", "-Command", $frontendCmd

Write-Host "`nBoth servers have launched in dedicated windows!" -ForegroundColor Green
Write-Host "Frontend Portal:  http://localhost:5173" -ForegroundColor White
Write-Host "Backend API/Docs: http://127.0.0.1:8000/docs" -ForegroundColor White
Write-Host "=========================================" -ForegroundColor Cyan
