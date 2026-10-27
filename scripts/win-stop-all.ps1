# Speculator 系统停止脚本 (PowerShell 版本)
# 使用方法：在 PowerShell 中运行 .\scripts\win-stop-all.ps1
# 参数：-Verbose  显示详细进程信息

param(
    [switch]$Verbose
)

$ErrorActionPreference = "Continue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot

Write-Host "Speculator 系统停止脚本 (Windows PowerShell)" -ForegroundColor Yellow
Write-Host "==============================" -ForegroundColor Yellow
Write-Host ""

# 按命令行查找进程
function Find-ProcessByCommandLine {
    param([string]$Pattern)
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*$Pattern*" }
}

# 获取占用指定端口的进程 ID
function Get-PidsOnPort {
    param([int]$Port)
    (Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue).OwningProcess | Select-Object -Unique
}

# 等待进程退出（超时后强制杀死）
function Wait-ProcessOrKill {
    param([int]$ProcId, [int]$TimeoutSeconds = 5)
    $proc = Get-Process -Id $ProcId -ErrorAction SilentlyContinue
    if (-not $proc) { return }
    if (-not $proc.WaitForExit($TimeoutSeconds * 1000)) {
        Write-Host "   未响应，强制停止..." -ForegroundColor Yellow
        Stop-Process -Id $ProcId -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "查找进程..." -ForegroundColor Cyan

# 查找 Celery Worker
$WorkerProcs = Find-ProcessByCommandLine "celery*worker"
$AllCeleryProcs = Find-ProcessByCommandLine "celery"
if ($WorkerProcs) {
    $MainWorker = $WorkerProcs | Select-Object -First 1
    Write-Host "Celery Worker：主进程 PID $($MainWorker.ProcessId)（共 $($AllCeleryProcs.Count) 个相关进程）" -ForegroundColor Green
    if ($Verbose -and $AllCeleryProcs.Count -gt 1) {
        $ids = ($AllCeleryProcs | ForEach-Object { $_.ProcessId }) -join ", "
        Write-Host "   相关进程：$ids" -ForegroundColor Gray
    }
} else {
    Write-Host "Celery Worker：未运行" -ForegroundColor DarkGray
}

# 查找 FastAPI/Uvicorn
$ApiProcs = Find-ProcessByCommandLine "uvicorn*services.api.app"
$AllUvicornProcs = Find-ProcessByCommandLine "uvicorn"
if ($ApiProcs) {
    $MainApi = $ApiProcs | Select-Object -First 1
    Write-Host "FastAPI：主进程 PID $($MainApi.ProcessId)（共 $($AllUvicornProcs.Count) 个相关进程）" -ForegroundColor Green
    if ($Verbose -and $AllUvicornProcs.Count -gt 1) {
        $ids = ($AllUvicornProcs | ForEach-Object { $_.ProcessId }) -join ", "
        Write-Host "   相关进程：$ids" -ForegroundColor Gray
    }
} else {
    Write-Host "FastAPI：未运行" -ForegroundColor DarkGray
}

# 查找 Vite/前端
$FrontendProcs = Find-ProcessByCommandLine "vite"
if (-not $FrontendProcs) {
    $FrontendProcs = Find-ProcessByCommandLine "npm*run*dev"
}
if ($FrontendProcs) {
    $ids = ($FrontendProcs | ForEach-Object { $_.ProcessId }) -join ", "
    Write-Host "前端服务：PID $ids" -ForegroundColor Green
} else {
    Write-Host "前端服务：未运行" -ForegroundColor DarkGray
}

Write-Host ""
Write-Host "==============================" -ForegroundColor Yellow
$Confirm = Read-Host "确认停止所有服务？(y/N)"

if ($Confirm -match "^[Yy]$") {
    Write-Host ""
    Write-Host "正在停止服务..." -ForegroundColor Yellow

    # 1. 停止前端（最快）
    if ($FrontendProcs) {
        Write-Host "停止前端服务..." -ForegroundColor Yellow
        $FrontendProcs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }

    # 2. 停止 API（等待最多 5 秒）
    if ($ApiProcs) {
        Write-Host "停止 API 服务..." -ForegroundColor Yellow
        $MainApiId = $ApiProcs[0].ProcessId
        Stop-Process -Id $MainApiId -ErrorAction SilentlyContinue
        Wait-ProcessOrKill -ProcId $MainApiId -TimeoutSeconds 5
    }

    # 3. 停止 Celery Worker（先停进程等待退出，再清 broker 队列）
    if ($WorkerProcs) {
        Write-Host "停止 Celery Worker..." -ForegroundColor Yellow

        # 先发停止信号，等待进程完全退出
        # 必须先等退出：task_acks_late=True 会在进程退出时把 in-flight 消息放回队列
        $MainWorkerId = $WorkerProcs[0].ProcessId
        Stop-Process -Id $MainWorkerId -ErrorAction SilentlyContinue
        Wait-ProcessOrKill -ProcId $MainWorkerId -TimeoutSeconds 8

        # Worker 已退出后再清队列（包含 re-queued 的 in-flight 消息）
        try {
            $RedisPort = python -c "from config import get_config; print(get_config().ports.redis)" 2>$null
            if (-not $RedisPort) { $RedisPort = "6379" }
            redis-cli -p $RedisPort del collector sentiment predictor | Out-Null
            Write-Host "   已清空 broker 队列" -ForegroundColor Gray
        } catch {}
    }

    # 4. 清理残留进程（包括 uvicorn --reload 的子进程、Celery 的 multiprocessing 子进程）
    Write-Host "清理残留进程..." -ForegroundColor Yellow
    Find-ProcessByCommandLine "uvicorn.*services.api.app" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Find-ProcessByCommandLine "vite.*frontend" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Find-ProcessByCommandLine "celery.*worker" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Find-ProcessByCommandLine "celery.*beat" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

    # Celery 用 multiprocessing.spawn 衍生子进程，命令行不含 "celery"，需单独清理
    if ($MainWorkerId) {
        Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $MainWorkerId } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }

    # 清理所有仍占用 8188 端口的进程（uvicorn reload worker 会继承端口）
    foreach ($procId in (Get-PidsOnPort 8188)) {
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    }

    Write-Host ""
    Write-Host "所有服务已停止" -ForegroundColor Green
} else {
    Write-Host "已取消" -ForegroundColor Red
}

Write-Host ""
Write-Host "再见！" -ForegroundColor Green
