# Speculator 系统快速停止脚本 (PowerShell 版本)
# 使用方法：在 PowerShell 中运行 .\scripts\win-quick-stop.ps1
# 不询问确认，直接强制停止所有服务

$ErrorActionPreference = "Continue"

Write-Host "Speculator 系统快速停止脚本 (Windows PowerShell)" -ForegroundColor Yellow
Write-Host "==============================" -ForegroundColor Yellow
Write-Host ""

Write-Host "正在快速停止服务..." -ForegroundColor Yellow

# 获取占用指定端口的进程 ID
function Get-PidsOnPort {
    param([int]$Port)
    (Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue).OwningProcess | Select-Object -Unique
}

# 按命令行强制停止所有匹配进程，并输出数量
function Stop-ByCommandLine {
    param([string]$Pattern, [string]$Label)
    $procs = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*$Pattern*" }
    if ($procs) {
        Write-Host "停止 $Label ($($procs.Count) 个进程)..." -ForegroundColor Yellow
        $procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }
}

# 1. 停止前端
Stop-ByCommandLine "vite.*frontend" "前端服务 (vite)"

# 2. 停止 API
Stop-ByCommandLine "uvicorn.*services.api.app" "API 服务 (uvicorn)"

# 3. 停止 Celery Worker
$WorkerProcs = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*celery*worker*" }
if ($WorkerProcs) {
    Write-Host "停止 Celery Worker ($($WorkerProcs.Count) 个进程)..." -ForegroundColor Yellow
    $WorkerProcs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

    # Celery 用 multiprocessing.spawn 衍生子进程，命令行不含 "celery"，需单独清理
    $MainWorkerPid = ($WorkerProcs | Select-Object -First 1).ProcessId
    if ($MainWorkerPid) {
        Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $MainWorkerPid } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }
}

# 3.1 停止 Celery Beat
$BeatProcs = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*celery*beat*" }
if ($BeatProcs) {
    Write-Host "停止 Celery Beat ($($BeatProcs.Count) 个进程)..." -ForegroundColor Yellow
    $BeatProcs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

# 4. 释放端口
Write-Host "释放端口..." -ForegroundColor Yellow
foreach ($port in @(8188, 3088)) {
    $procIds = Get-PidsOnPort $port
    if ($procIds) {
        Write-Host "   释放端口 $port (PID: $($procIds -join ', '))" -ForegroundColor Gray
        foreach ($procId in $procIds) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        }
    }
}

Write-Host ""
Write-Host "所有服务已强制停止" -ForegroundColor Green
Write-Host "再见！" -ForegroundColor Green
