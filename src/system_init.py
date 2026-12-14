"""
系统初始化模块（重构版 - SQLAlchemy ORM）

负责系统启动时的所有初始化工作：
1. 数据库初始化（新闻相关表结构创建）
2. 任务数据库初始化（任务相关表结构创建）
3. 缓存系统初始化（清理过期缓存）
4. 数据源管理器初始化（K 线数据源、市场数据服务）

注意：默认任务配置初始化已禁用，需通过前端手动创建

这个模块属于 src 层，负责对底层资源进行初始化
"""
import os
from pathlib import Path

from sqlalchemy import inspect

from src.storage.sqlalchemy_db import get_database
from src.monitor.logger import services_logger
from config import get_config

config = get_config()

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ALEMBIC_INI = _PROJECT_ROOT / "alembic.ini"
# 项目的基线 revision id——既有 DB 首次引入 Alembic 时 stamp 到这里，
# 再 upgrade head，所有 post-baseline 的 revision 都会跑一遍（migration 需幂等）。
_BASELINE_REVISION = "70bd8532560f"


def _run_alembic_upgrade(db, db_label: str = "") -> None:
    """
    自动管理 schema 版本：
    - DB 没有 alembic_version 表、但已有业务表 → 视为"引入 Alembic 之前的既有库"，
      stamp 到 baseline 然后 upgrade head，补齐 baseline 后的所有迁移。
      要求：所有 revision 的 upgrade 都是幂等的（列已存在则跳过），这样对
      "已跟上 head"的 DB 和"仍落后"的 DB 都能安全运行。
    - DB 有 alembic_version 表 → upgrade head。
    - 全新 DB（没有任何业务表）→ create_all 已建完表，stamp head。

    项目里 speculator.db 和 app.db 共用同一套 ORM metadata（历史遗留），
    两个库都需要跑一次迁移。通过 attributes["db_url_override"] 切换目标库。

    失败行为：
    - 默认记录 ERROR + traceback，不中断启动（避免 schema 问题让整个服务起不来）
    - 设环境变量 ALEMBIC_FAIL_FAST=1 时，迁移失败 raise 出去让 systemd/docker 感知
    """
    prefix = f"[alembic:{db_label or db.db_path.name}]"
    try:
        from alembic import command
        from alembic.config import Config as AlembicConfig

        alembic_cfg = AlembicConfig(str(_ALEMBIC_INI))
        alembic_cfg.attributes["db_url_override"] = f"sqlite:///{db.db_path}"

        inspector = inspect(db.engine)
        existing_tables = set(inspector.get_table_names())
        has_version_table = 'alembic_version' in existing_tables
        has_business_tables = any(t != 'alembic_version' for t in existing_tables)

        if not has_version_table:
            if has_business_tables:
                services_logger.info(f"{prefix} 既有 DB 无版本标记，stamp baseline → upgrade head")
                command.stamp(alembic_cfg, _BASELINE_REVISION)
                command.upgrade(alembic_cfg, "head")
            else:
                services_logger.info(f"{prefix} 全新 DB，stamp 到 head")
                command.stamp(alembic_cfg, "head")
        else:
            services_logger.info(f"{prefix} 执行 upgrade head")
            command.upgrade(alembic_cfg, "head")

        services_logger.info(f"✓ {prefix} 迁移检查完成")
    except Exception as e:
        services_logger.error(
            f"{prefix} !!! SCHEMA MIGRATION FAILED !!! service may hit column-not-found "
            f"errors at runtime. error: {e}"
        )
        import traceback
        traceback.print_exc()
        if os.getenv("ALEMBIC_FAIL_FAST") == "1":
            raise


class SystemInitializer:
    """系统初始化器"""
    
    @staticmethod
    def init_database():
        """
        初始化数据库表结构（使用 SQLAlchemy ORM）
        
        这是系统启动时的第一个步骤，确保所有必要的表都存在
        """
        services_logger.info("开始初始化数据库表结构...")
        
        try:
            # 触发所有模型注册到 Base.metadata
            from src.storage.task import SentimentTaskConfig, SentimentTaskLog, CollectorTaskConfig, DailyReportConfig, DailyReport, DailyReportLog  # noqa: F401
            from src.storage.agent_session import AgentSessionLog, AgentSessionEvent  # noqa: F401

            # 初始化主数据库（speculator.db）
            db = get_database(config.database.path)
            db.init_tables()
            _run_alembic_upgrade(db, "speculator")

            # 初始化 app.db（agent session log 使用的数据库）
            app_db = get_database()
            app_db.init_tables()
            _run_alembic_upgrade(app_db, "app")

            services_logger.info("✓ 数据库表初始化完成")
            services_logger.debug(f"数据库路径：{config.database.path}")
            
            # 注意：不要关闭数据库连接，因为使用了单例模式
            return True
            
        except Exception as e:
            services_logger.error(f"数据库初始化失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    @staticmethod
    def init_task_database():
        """
        初始化任务数据库表结构
        
        使用 SQLAlchemy ORM 初始化任务相关的表
        """
        services_logger.info("开始初始化任务数据库表结构...")
        
        try:
            # 使用统一的数据库路径
            task_db = get_database(config.database.path)
            
            # 导入所有任务模型（触发 Base.metadata 注册）
            from src.storage.task import SentimentTaskConfig, SentimentTaskLog, CollectorTaskConfig, DailyReportConfig, DailyReport, DailyReportLog
            from src.storage.agent_session import AgentSessionLog, AgentSessionEvent  # noqa: F401
            
            # 初始化表结构 + 跑 Alembic
            task_db.init_tables()
            _run_alembic_upgrade(task_db, "speculator(task)")

            # 初始化默认日报配置（如果不存在）
            SystemInitializer.init_daily_report_config(task_db)

            services_logger.info("✓ 任务数据库表初始化完成")

            # 注意：get_database 是按 path 缓存的单例，不能 close
            # （close 后同 path 的下次获取还是拿到这个被 close 的实例）
            return True
            
        except Exception as e:
            services_logger.error(f"任务数据库初始化失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    @staticmethod
    def init_cache():
        """
        初始化缓存系统
        
        初始化全局缓存管理器
        """
        services_logger.info("初始化缓存系统...")
        
        try:
            from src.market_data.cache import global_cache, cleanup_expired_cache
            
            # 清理过期的缓存
            cleanup_expired_cache()
            
            services_logger.info("✓ 缓存系统初始化完成")
            return True
            
        except Exception as e:
            services_logger.error(f"缓存系统初始化失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    @staticmethod
    def init_data_sources():
        """
        初始化数据源管理器
        
        初始化 K 线数据源管理器和市场数据服务
        """
        services_logger.info("初始化数据源管理器...")
        
        try:
            from src.market_data import MarketData
            
            # 初始化市场数据服务（会自动初始化 KlineSourceManager）
            market_data = MarketData(enable_cache=True)
            
            services_logger.info("✓ 数据源管理器初始化完成")
            return True
            
        except Exception as e:
            services_logger.error(f"数据源管理器初始化失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    @staticmethod
    def init_trading_agent_database():
        """初始化交易 Agent 数据库（data/trading_agent.sqlite）"""
        services_logger.info("初始化交易 Agent 数据库...")
        try:
            from src.agents.trading_agent.database.init_db import init_database
            success = init_database()
            if success:
                services_logger.info("✓ 交易 Agent 数据库初始化完成")
            return success
        except Exception as e:
            services_logger.error(f"交易 Agent 数据库初始化失败：{e}")
            import traceback
            traceback.print_exc()
            return False

    @staticmethod
    def init_mcp_servers():
        """
        初始化并启动 MCP Server
        
        从配置文件中读取 MCP Server 配置，启动所有启用的 Server
        """
        services_logger.info("初始化 MCP Server...")
        
        try:
            from src.agents.mcp.server_manager import global_mcp_server_manager
            
            # 检查是否启用 MCP
            if not hasattr(config, 'mcp') or not config.mcp.enabled:
                services_logger.info("ℹ️  MCP 功能未启用，跳过启动")
                return True
            
            servers = config.mcp.servers
            
            if not servers:
                services_logger.info("ℹ️  没有配置 MCP Server")
                return True
            
            started_count = 0
            
            # 启动每个配置的 Server
            for server_name, server_config in servers.items():
                # 检查是否启用
                if not server_config.enabled:
                    services_logger.debug(f"⏭️  MCP Server '{server_name}' 未启用，跳过")
                    continue
                
                # 获取启动参数
                command = server_config.command
                args = server_config.args
                port = server_config.port
                
                if not command:
                    services_logger.error(f"MCP Server '{server_name}' 缺少 command 配置")
                    continue
                
                # 添加端口参数
                if port:
                    args.extend(['--port', str(port)])
                
                # 启动 Server
                success = global_mcp_server_manager.start_server(
                    name=server_name,
                    command=command,
                    args=args,
                    port=port
                )
                
                if success:
                    started_count += 1
            
            services_logger.info(f"✅ MCP Server 初始化完成，启动 {started_count} 个 Server")
            return True
            
        except Exception as e:
            services_logger.error(f"MCP Server 初始化失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    @staticmethod
    def init_daily_report_config(task_db):
        """
        初始化默认日报配置
        
        如果系统中没有日报配置，创建默认配置
        """
        try:
            from src.storage.task import DailyReportConfig
            from croniter import croniter
            from datetime import datetime
            
            with task_db.session_scope() as session:
                config_obj = session.query(DailyReportConfig).first()
                
                if not config_obj:
                    services_logger.info("创建默认日报任务配置...")
                    
                    cron_expression = '0 8 * * *'
                    # 计算下次执行时间
                    next_run = None
                    try:
                        cron = croniter(cron_expression, datetime.now())
                        next_run = cron.get_next(datetime)
                    except Exception as e:
                        services_logger.warning(f"计算下次执行时间失败：{e}")
                    
                    config_obj = DailyReportConfig(
                        cron_expression=cron_expression,
                        enabled=True,
                        sectors=["沪深 A 股", "创业板"],
                        stocks=[],
                        kline_period='daily',
                        kline_pred_len=7,
                        next_run=next_run
                    )
                    session.add(config_obj)
                    services_logger.info("✓ 默认日报任务配置已创建")
                else:
                    services_logger.info("✓ 日报任务配置已存在")
                    
        except Exception as e:
            services_logger.error(f"日报配置初始化失败：{e}")
            import traceback
            traceback.print_exc()
    
    @staticmethod
    def sync_task_registry():
        """
        同步已启用任务到 Redis 队列
        
        系统启动时调用，确保 Redis 队列与所有配置表的 enabled 状态一致。
        """
        services_logger.info("同步已启用任务到 Redis 队列...")
        
        try:
            from src.storage.redis_task_queue import redis_task_queue
            
            result = redis_task_queue.sync_from_configs()
            
            total_registered = sum(v['added'] for v in result.values())
            total_unregistered = sum(v['removed'] for v in result.values())
            
            services_logger.info(
                f"✓ 任务队列同步完成：注册 {total_registered} 个，注销 {total_unregistered} 个"
            )
            return True
            
        except Exception as e:
            services_logger.error(f"任务队列同步失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    @staticmethod
    async def init_mcp_clients():
        """
        连接所有 MCP 服务器并预载工具（异步，FastAPI startup 专用）。

        在进程已启动之后，将每个 enabled 的 MCP Server 连接并注入
        global_tool_loader，此后每个新建 Agent 都能直接读到工具列表。
        """
        services_logger.info("连接 MCP 客户端...")

        try:
            if not (hasattr(config, 'mcp') and config.mcp.enabled):
                services_logger.info("ℹ️  MCP 功能未启用，跳过连接")
                return True

            servers = getattr(config.mcp, 'servers', {})
            if not servers:
                services_logger.info("ℹ️  没有配置 MCP Server")
                return True

            from src.agents.mcp.tool_loader import global_tool_loader
            from src.agents.mcp.mcp_tool import MCPToolConfig

            import asyncio as _asyncio

            connected = 0
            for server_name, server_config in servers.items():
                if not getattr(server_config, 'enabled', False):
                    services_logger.debug(f"⏭️  MCP Server '{server_name}' 未启用，跳过")
                    continue

                port = getattr(server_config, 'port', None)
                command = getattr(server_config, 'command', None)

                if port:
                    connection_type = "sse"
                    connection_params = {"url": f"http://localhost:{port}/sse"}
                elif command:
                    connection_type = "stdio"
                    connection_params = {
                        "command": command,
                        "args": getattr(server_config, 'args', []),
                    }
                else:
                    services_logger.error(f"MCP Server '{server_name}' 缺少 port/command 配置")
                    continue

                mcp_config = MCPToolConfig(
                    name=server_name,
                    description=f"MCP Server: {server_name}",
                    connection_type=connection_type,
                    connection_params=connection_params,
                )

                # 等待进程就绪后再连接，最多重试 3 次
                await _asyncio.sleep(3)
                tool_infos = None
                for attempt in range(3):
                    tool_infos = await global_tool_loader.load_from_server(server_name, mcp_config)
                    if tool_infos:
                        break
                    if attempt < 2:
                        wait = 3 * (attempt + 1)
                        services_logger.debug(
                            f"MCP Server '{server_name}' 连接失败，{wait}s 后重试（{attempt+2}/3）..."
                        )
                        await _asyncio.sleep(wait)

                if tool_infos:
                    connected += 1
                    services_logger.info(
                        f"✅ MCP Server '{server_name}' 已连接，加载 {len(tool_infos)} 个工具"
                    )
                else:
                    services_logger.error(f"❌ MCP Server '{server_name}' 连接失败，已跳过")

            services_logger.info(f"✅ MCP 客户端初始化完成，连接 {connected} 个 Server")
            return True

        except Exception as e:
            services_logger.error(f"MCP 客户端初始化失败：{e}")
            import traceback
            traceback.print_exc()
            return False

    @staticmethod
    def cleanup_mcp_servers():
        """
        清理 MCP Server 资源
        
        停止所有运行中的 MCP Server
        """
        services_logger.info("清理 MCP Server...")
        
        try:
            from src.agents.mcp.server_manager import global_mcp_server_manager
            
            # 停止所有 Server
            global_mcp_server_manager.stop_all_servers()
            
            services_logger.info("✅ MCP Server 清理完成")
            return True
            
        except Exception as e:
            services_logger.error(f"MCP Server 清理失败：{e}")
            import traceback
            traceback.print_exc()
            return False
    
    @classmethod
    def initialize_all(cls):
        """
        执行完整的系统初始化流程
        
        这是系统启动时的主入口，按顺序执行所有初始化步骤
        
        Returns:
            bool: 初始化是否成功
        """
        services_logger.info("=" * 60)
        services_logger.info("系统初始化开始")
        services_logger.info("=" * 60)
        
        # 步骤 1: 初始化数据库（新闻相关表）
        if not cls.init_database():
            services_logger.error("数据库初始化失败，系统无法启动")
            return False
        
        # 步骤 2: 初始化任务数据库（任务相关表）
        if not cls.init_task_database():
            services_logger.error("任务数据库初始化失败，系统无法启动")
            return False
        
        # 步骤 3: 初始化缓存系统
        if not cls.init_cache():
            services_logger.error("缓存系统初始化失败，但系统可以继续运行")
        
        # 步骤 4: 初始化数据源管理器
        if not cls.init_data_sources():
            services_logger.error("数据源管理器初始化失败，但系统可以继续运行")
        
        # 步骤 5: 初始化交易 Agent 数据库
        if not cls.init_trading_agent_database():
            services_logger.error("交易 Agent 数据库初始化失败，但系统可以继续运行")

        # 步骤 6: 初始化 MCP Server
        if not cls.init_mcp_servers():
            services_logger.error("MCP Server 初始化失败，但系统可以继续运行")
        
        # 步骤 7: 同步已启用任务到 task_registry
        if not cls.sync_task_registry():
            services_logger.error("任务注册表同步失败，但系统可以继续运行")
        
        # 步骤 7: 初始化默认任务（已禁用）
        # if not cls.init_default_tasks():
        #     services_logger.warning("默认任务初始化失败，但系统可以继续运行")
        
        services_logger.info("=" * 60)
        services_logger.info("系统初始化完成")
        services_logger.info("=" * 60)
        
        return True


def initialize_system():
    """
    系统初始化入口函数
    
    这个函数应该在应用启动时调用（如 FastAPI 的 startup_event）
    
    Returns:
        bool: 初始化是否成功
    """
    return SystemInitializer.initialize_all()


if __name__ == "__main__":
    # 直接运行此脚本进行系统初始化
    success = initialize_system()
    if success:
        print("\n✓ 系统初始化成功")
    else:
        print("\n✗ 系统初始化失败")
        import sys
        sys.exit(1)
