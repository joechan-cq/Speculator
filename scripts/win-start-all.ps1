# Speculator 系统一键启动脚本 (PowerShell 版本)
# 使用方法：在 PowerShell 中运行 .\scripts\win-start-all.ps1

# 设置错误处理
$ErrorActionPreference = "Continue"

# 获取脚本所在目录和项目根目录
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir

# 切换到项目根目录
Set-Location $ProjectRoot

Write-Host "🚀 Speculator 系统一键启动脚本 (PowerShell)" -ForegroundColor Cyan
Write-Host "==============================" -ForegroundColor Cyan
Write-Host ""

# 辅助函数：按命令行查找进程
function Find-ProcessByCommandLine {
    param([string]$Pattern)
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*$Pattern*" }
}

# 辅助函数：获取占用指定端口的进程 ID
function Get-PidsOnPort {
    param([int]$Port)
    (Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue).OwningProcess | Select-Object -Unique
}

# 清理函数 - 停止所有服务
function Cleanup {
    Write-Host ""
    Write-Host "==============================" -ForegroundColor Yellow
    Write-Host "🛑 正在停止所有服务..." -ForegroundColor Yellow
    Write-Host "==============================" -ForegroundColor Yellow

    # 1. 先停止前端服务（最快）
    if ($script:FrontendProcess) {
        Write-Host "⏹️  停止前端服务 (PID: $($script:FrontendProcess.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $script:FrontendProcess.Id -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 1
        Get-Process -Id $script:FrontendProcess.Id -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    }

    # 2. 停止 API 服务（发送 SIGTERM，等待 5 秒，不行就强制停止）
    if ($script:ApiProcess) {
        Write-Host "⏹️  停止 API 服务 (PID: $($script:ApiProcess.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $script:ApiProcess.Id -ErrorAction SilentlyContinue

        $waited = 0
        while ($waited -lt 5) {
            $proc = Get-Process -Id $script:ApiProcess.Id -ErrorAction SilentlyContinue
            if (-not $proc) { break }
            Start-Sleep -Seconds 1
            $waited++
        }

        if (Get-Process -Id $script:ApiProcess.Id -ErrorAction SilentlyContinue) {
            Write-Host "⚠️  API 服务未响应 SIGTERM，强制停止..." -ForegroundColor Yellow
            Stop-Process -Id $script:ApiProcess.Id -Force -ErrorAction SilentlyContinue
        }
    }

    # 3. 停止 Celery Worker（必须先等进程退出，再清 broker 队列）
    if ($script:WorkerProcess) {
        Write-Host "⏹️  停止 Celery Worker (PID: $($script:WorkerProcess.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $script:WorkerProcess.Id -ErrorAction SilentlyContinue

        $waited = 0
        while ($waited -lt 8) {
            if ($script:WorkerProcess.HasExited) { break }
            Start-Sleep -Seconds 1
            $waited++
        }

        if (-not $script:WorkerProcess.HasExited) {
            Write-Host "⚠️  Worker 未响应 SIGTERM，强制停止..." -ForegroundColor Yellow
            Stop-Process -Id $script:WorkerProcess.Id -Force -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 1
        }

        # Worker 完全退出后再清队列（含 re-queued in-flight 消息）
        $RedisPort = python -c "from config import get_config; print(get_config().ports.redis)" 2>$null
        if (-not $RedisPort) { $RedisPort = "6379" }
        redis-cli -p $RedisPort del collector sentiment predictor | Out-Null
        Write-Host "   已清空 broker 队列" -ForegroundColor Gray
    }

    # 4. 清理可能残留的进程
    Write-Host "🧹 清理残留进程..." -ForegroundColor Yellow

    # Celery multiprocessing.spawn 衍生的子进程（命令行不含 "celery"，通过父进程 PID 清理）
    if ($script:WorkerProcess) {
        Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $script:WorkerProcess.Id } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }

    # uvicorn、vite、celery 残留进程
    Find-ProcessByCommandLine "uvicorn.*services.api.app" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Find-ProcessByCommandLine "vite.*frontend" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Find-ProcessByCommandLine "celery.*worker" | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

    # 清理所有仍占用 8188 端口的进程（uvicorn --reload 的 worker 子进程，命令行不含 "uvicorn"）
    $Stale8188 = Get-PidsOnPort 8188
    if ($Stale8188) {
        foreach ($procId in $Stale8188) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        }
    }

    Write-Host ""
    Write-Host "✅ 所有服务已停止" -ForegroundColor Green
    Write-Host "👋 再见！" -ForegroundColor Green
    exit 0
}

# 检查 Redis 是否运行
Write-Host "📊 检查 Redis 服务..." -ForegroundColor Cyan
try {
    $RedisCheck = redis-cli ping 2>&1
    if ($RedisCheck -ne "PONG") {
        throw "Redis 未响应"
    }
    Write-Host "✅ Redis 运行正常" -ForegroundColor Green
} catch {
    Write-Host "❌ Redis 未运行，请先启动 Redis:" -ForegroundColor Red
    Write-Host "   Windows: 启动 Redis 服务或使用 WSL2" -ForegroundColor Yellow
    Write-Host "   Docker: docker run -d -p 6379:6379 redis:latest" -ForegroundColor Yellow
    exit 1
}
Write-Host ""

# 启动 Celery Worker
Write-Host "👷 启动 Celery Worker..." -ForegroundColor Cyan
$LogDir = Join-Path $ProjectRoot "logs"
if (!(Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

# 清空 Celery broker 队列中的历史积压消息，防止启动时批量重跑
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
# Windows 兼容性：使用 solo 池（Windows 不支持 prefork 池）
$WorkerArgs = @(
    "-A", "services.celery_config",
    "worker",
    "--loglevel=info",
    "--pool=solo",
    "-Q", "collector,sentiment,predictor",
    "-f", $WorkerLogFile
)
$script:WorkerProcess = Start-Process -FilePath "celery" -ArgumentList $WorkerArgs -PassThru -NoNewWindow
Write-Host "✅ Worker 已启动 (PID: $($script:WorkerProcess.Id), 池：solo, 队列：collector,sentiment,predictor)" -ForegroundColor Green
Write-Host "   日志文件：$WorkerLogFile" -ForegroundColor Gray
Write-Host ""

# 等待 2 秒
Start-Sleep -Seconds 2

# 启动 FastAPI
Write-Host "🌐 启动 FastAPI 服务..." -ForegroundColor Cyan

# 清理占用端口的残留进程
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
$script:ApiProcess = Start-Process -FilePath "python" -ArgumentList $ApiArgs -PassThru -NoNewWindow
Write-Host "✅ API 服务已启动 (PID: $($script:ApiProcess.Id))" -ForegroundColor Green
Write-Host ""

# 启动前端
Write-Host "🎨 启动前端开发服务器..." -ForegroundColor Cyan
$FrontendPath = Join-Path $ProjectRoot "frontend"
if ((Test-Path $FrontendPath) -and (Test-Path (Join-Path $FrontendPath "package.json"))) {
    $NpmArgs = @("run", "dev")
    $script:FrontendProcess = Start-Process -FilePath "npm" -ArgumentList $NpmArgs -WorkingDirectory $FrontendPath -PassThru -NoNewWindow
    Write-Host "✅ 前端服务已启动 (PID: $($script:FrontendProcess.Id))" -ForegroundColor Green
} else {
    Write-Host "⚠️  前端目录不存在或未初始化" -ForegroundColor Yellow
    Write-Host "   请先运行：cd frontend && npm install" -ForegroundColor Yellow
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

# 等待用户中断
try {
    while ($true) {
        Start-Sleep -Seconds 1
    }
} finally {
    Cleanup
}
