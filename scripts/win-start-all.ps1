# Speculator 系统一键启动脚本 (PowerShell 版本)
# 使用方法：在 PowerShell 中运行 .\scripts\win-start-all.ps1

$ErrorActionPreference = "Continue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot

Write-Host "🚀 Speculator 系统一键启动脚本 (PowerShell)" -ForegroundColor Cyan
Write-Host "==============================" -ForegroundColor Cyan
Write-Host ""

# 辅助函数：按命令行查找进程
function Find-ProcessByCommandLine {
    param([string]$Pattern)
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*$Pattern*" }
}

function Get-PidsOnPort {
    param([int]$Port)
    (Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue).OwningProcess | Select-Object -Unique
}

function Stop-ProcessGracefully {
    param(
        [System.Diagnostics.Process]$Proc,
        [int]$TimeoutSeconds = 5,
        [string]$Name = "进程"
    )
    if (-not $Proc -or $Proc.HasExited) { return }

    $procId = $Proc.Id
    Write-Host "⏹️  停止 $Name (PID: $procId)..." -ForegroundColor Yellow

    # 先尝试优雅停止
    try { $Proc.CloseMainWindow() | Out-Null } catch {}
    Stop-Process -Id $procId -ErrorAction SilentlyContinue

    $waited = 0
    while ($waited -lt $TimeoutSeconds) {
        $stillRunning = Get-Process -Id $procId -ErrorAction SilentlyContinue
        if (-not $stillRunning) { return }
        Start-Sleep -Seconds 1
        $waited++
    }

    # 超时强制停止
    $stillRunning = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($stillRunning) {
        Write-Host "   ⚠️  $Name 未响应，强制停止..." -ForegroundColor Yellow
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        Start-Sleep -Milliseconds 500
    }
}

function Cleanup {
    Write-Host ""
    Write-Host "==============================" -ForegroundColor Yellow
    Write-Host "🛑 正在停止所有服务..." -ForegroundColor Yellow
    Write-Host "==============================" -ForegroundColor Yellow

    # 1. 先停止前端（最快）
    Stop-ProcessGracefully -Proc $script:FrontendProc -TimeoutSeconds 3 -Name "前端服务"

    # 2. 停止 API 服务（等待最多 5 秒）
    Stop-ProcessGracefully -Proc $script:ApiProc -TimeoutSeconds 5 -Name "API 服务"

    # 3. 停止 Celery Worker（必须先等进程退出，再清 broker 队列）
    $workerPid = 0
    if ($script:WorkerProc -and -not $script:WorkerProc.HasExited) {
        $workerPid = $script:WorkerProc.Id
    }
    Stop-ProcessGracefully -Proc $script:WorkerProc -TimeoutSeconds 8 -Name "Celery Worker"

    # Worker 完全退出后再清队列（含 re-queued in-flight 消息）
    Start-Sleep -Seconds 1
    $RedisPort = python -c "from config import get_config; print(get_config().ports.redis)" 2>$null
    if (-not $RedisPort) { $RedisPort = "6379" }
    redis-cli -p $RedisPort del collector sentiment predictor 2>$null | Out-Null
    Write-Host "   已清空 broker 队列" -ForegroundColor Gray

    # 4. 清理可能残留的进程
    Write-Host "🧹 清理残留进程..." -ForegroundColor Yellow

    Find-ProcessByCommandLine "uvicorn.*services.api.app" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Find-ProcessByCommandLine "vite" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Find-ProcessByCommandLine "celery.*worker" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Find-ProcessByCommandLine "celery.*beat" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

    # Celery multiprocessing.spawn 子进程（命令行不含 "celery"，通过父进程 PID 清理）
    if ($workerPid -ne 0) {
        Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $workerPid } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }

    # 清理所有仍占用 8188/3088 端口的残留进程
    foreach ($port in @(8188, 3088)) {
        foreach ($procId in (Get-PidsOnPort $port)) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        }
    }

    Write-Host ""
    Write-Host "✅ 所有服务已停止" -ForegroundColor Green
    Write-Host "👋 再见！" -ForegroundColor Green
    exit 0
}

# ── 检查 Redis ──
Write-Host "📊 检查 Redis 服务..." -ForegroundColor Cyan
try {
    $RedisCheck = redis-cli ping 2>&1
    if ($RedisCheck -ne "PONG") { throw "Redis 未响应" }
    Write-Host "✅ Redis 运行正常" -ForegroundColor Green
} catch {
    Write-Host "❌ Redis 未运行，请先启动 Redis:" -ForegroundColor Red
    Write-Host "   Windows: 启动 Redis 服务或使用 WSL2" -ForegroundColor Yellow
    Write-Host "   Docker: docker run -d -p 6379:6379 redis:latest" -ForegroundColor Yellow
    exit 1
}
Write-Host ""

# ── 启动 Celery Worker ──
Write-Host "👷 启动 Celery Worker..." -ForegroundColor Cyan
$LogDir = Join-Path $ProjectRoot "logs"
if (!(Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }

# 启动前清空历史积压队列
Write-Host "🧹 清空 Celery 历史积压队列..." -ForegroundColor Cyan
$RedisPort = python -c "from config import get_config; print(get_config().ports.redis)" 2>$null
if (-not $RedisPort) { $RedisPort = "6379" }
redis-cli -p $RedisPort del collector sentiment predictor 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ 队列已清空" -ForegroundColor Green
} else {
    Write-Host "⚠️  队列清空失败（Redis 未连接？）" -ForegroundColor Yellow
}
Write-Host ""

$WorkerLogFile = Join-Path $LogDir "celery-worker.log"
$WorkerArgs = @(
    "-A", "services.celery_config",
    "worker",
    "--loglevel=info",
    "--pool=solo",
    "-Q", "collector,sentiment,predictor",
    "-f", $WorkerLogFile
)
$script:WorkerProc = Start-Process -FilePath "celery" -ArgumentList $WorkerArgs -PassThru -NoNewWindow
Write-Host "✅ Worker 已启动 (PID: $($script:WorkerProc.Id), 池：solo, 队列：collector,sentiment,predictor)" -ForegroundColor Green
Write-Host "   日志文件：$WorkerLogFile" -ForegroundColor Gray
Write-Host ""

Start-Sleep -Seconds 2

# ── 启动 Celery Beat（定时调度器，发 beat_schedule 里的任务到队列）──
Write-Host "⏰ 启动 Celery Beat..." -ForegroundColor Cyan
# 启动前必清旧 schedule 状态文件（PersistentScheduler 会合并旧 entries，可能保留失效 crontab）
Get-ChildItem -Path $PSScriptRoot/.. -Filter "celerybeat-schedule*" -Force -ErrorAction SilentlyContinue |
    ForEach-Object { Remove-Item $_.FullName -Force -ErrorAction SilentlyContinue }
Write-Host "   已清理 celerybeat-schedule 持久化状态" -ForegroundColor Gray
$BeatLogFile = Join-Path $LogDir "celery-beat.log"
$BeatArgs = @(
    "-A", "services.celery_config",
    "beat",
    "--loglevel=info",
    "-S", "celery.beat.Scheduler",   # 内存 Scheduler：不建 celerybeat-schedule 文件，避免旧 crontab 残留
    "-f", $BeatLogFile
)
$script:BeatProc = Start-Process -FilePath "celery" -ArgumentList $BeatArgs -PassThru -NoNewWindow
Write-Host "✅ Beat 已启动 (PID: $($script:BeatProc.Id))" -ForegroundColor Green
Write-Host "   日志文件：$BeatLogFile" -ForegroundColor Gray
Write-Host ""

Start-Sleep -Seconds 2

# ── 启动 FastAPI ──
Write-Host "🌐 启动 FastAPI 服务..." -ForegroundColor Cyan

$StalePids = Get-PidsOnPort 8188
if ($StalePids) {
    Write-Host "⚠️  端口 8188 被残留进程占用 (PID: $($StalePids -join ', '))，正在清理..." -ForegroundColor Yellow
    foreach ($procId in $StalePids) {
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 1
}

$ApiArgs = @(
    "-m", "uvicorn",
    "services.api.app:app",
    "--reload",
    "--host", "0.0.0.0",
    "--port", "8188"
)
$script:ApiProc = Start-Process -FilePath "python" -ArgumentList $ApiArgs -PassThru -NoNewWindow
Write-Host "✅ API 服务已启动 (PID: $($script:ApiProc.Id))" -ForegroundColor Green
Write-Host ""

# ── 启动前端 ──
Write-Host "🎨 启动前端开发服务器..." -ForegroundColor Cyan
$FrontendPath = Join-Path $ProjectRoot "frontend"
if ((Test-Path $FrontendPath) -and (Test-Path (Join-Path $FrontendPath "package.json"))) {
    $ViteEntry = Join-Path $FrontendPath "node_modules\vite\bin\vite.js"
    if (Test-Path $ViteEntry) {
        $script:FrontendProc = Start-Process -FilePath "node" -ArgumentList $ViteEntry -WorkingDirectory $FrontendPath -PassThru -NoNewWindow
        Write-Host "✅ 前端服务已启动 (PID: $($script:FrontendProc.Id))" -ForegroundColor Green
    } else {
        Write-Host "⚠️  vite.js 未找到，请先在 frontend 目录运行 npm install" -ForegroundColor Yellow
        $script:FrontendProc = $null
    }
} else {
    Write-Host "⚠️  前端目录不存在或未初始化" -ForegroundColor Yellow
    Write-Host "   请先运行：cd frontend && npm install" -ForegroundColor Yellow
    $script:FrontendProc = $null
}
Write-Host ""

Write-Host "==============================" -ForegroundColor Cyan
Write-Host "✨ 所有服务已启动!" -ForegroundColor Green
Write-Host ""
Write-Host "访问地址:" -ForegroundColor Cyan
Write-Host "  - 📖 API 文档：http://localhost:8188/docs" -ForegroundColor White
Write-Host "  - 🎨 前端页面：http://localhost:3088" -ForegroundColor White
Write-Host "  - 📊 Flower 监控：http://localhost:5556 (需单独安装 flower)" -ForegroundColor White
Write-Host ""
Write-Host "停止服务:" -ForegroundColor Cyan
Write-Host "  按 Ctrl+C 一键停止所有服务" -ForegroundColor White
Write-Host "  或关闭此 PowerShell 窗口" -ForegroundColor White
Write-Host ""
Write-Host "==============================" -ForegroundColor Cyan

try {
    while ($true) {
        Start-Sleep -Seconds 1
    }
} finally {
    Cleanup
}
