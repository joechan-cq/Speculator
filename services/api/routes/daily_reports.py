"""
日报任务管理 API 路由
"""
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime
from src.storage.task import DailyReportConfig, DailyReport, DailyReportLog
from src.storage.sqlalchemy_db import get_database
from src.monitor.logger import services_logger
from config import get_config

config = get_config()

router = APIRouter(prefix="/daily-reports", tags=["日报管理"])

# 初始化数据库
db = get_database(config.database.path)


# ==================== 请求模型 ====================

class DailyReportConfigUpdate(BaseModel):
    """更新日报配置请求"""
    cron_expression: Optional[str] = Field(None, description="Cron 表达式")
    enabled: Optional[bool] = Field(None, description="是否启用")
    sectors: Optional[list] = Field(None, description="关注板块列表")
    stocks: Optional[list] = Field(None, description="关注股票列表")
    kline_period: Optional[str] = Field(None, description="K 线周期")
    kline_pred_len: Optional[int] = Field(None, description="K 线预测长度")


# ==================== 配置管理 ====================

@router.get("/config", summary="获取日报配置")
async def get_daily_report_config():
    """获取日报任务配置（单例）"""
    try:
        with db.session_scope() as session:
            config_obj = session.query(DailyReportConfig).first()
            
            # 如果不存在，创建默认配置
            if not config_obj:
                from croniter import croniter
                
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
                session.flush()
                
                # 注册到 task_queue
                try:
                    from src.storage.redis_task_queue import redis_task_queue
                    redis_task_queue.add_task(int(config_obj.id), 'daily_report')  # type: ignore[arg-type]
                    services_logger.info(f"默认日报配置已注册到 task_queue：{config_obj.id}")
                except Exception as e:
                    services_logger.warning(f"注册日报任务失败：{e}")
            
            # 从 Redis 获取实时状态
            import json
            from src.storage.redis_client import get_redis_client
            redis_client = get_redis_client(db=2)
            redis_key = f"task:status:{config_obj.id}"
            redis_data = redis_client.get(redis_key)
            
            result = config_obj.to_dict()
            
            if redis_data:
                try:
                    status_info = json.loads(str(redis_data))
                    result['status'] = status_info.get('status', 'pending')
                    result['is_running'] = status_info.get('status') == 'running'
                except:
                    result['status'] = 'pending'
                    result['is_running'] = False
            else:
                result['status'] = 'pending'
                result['is_running'] = False
            
            return {
                'success': True,
                'data': result
            }
    except Exception as e:
        services_logger.error(f"获取日报配置失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/config", summary="更新日报配置")
async def update_daily_report_config(config_data: DailyReportConfigUpdate):
    """更新日报任务配置"""
    try:
        from croniter import croniter
        
        update_dict = config_data.model_dump(exclude_unset=True)
        config_id = None
        final_enabled = None
        
        with db.session_scope() as session:
            config_obj = session.query(DailyReportConfig).first()
            
            if not config_obj:
                raise HTTPException(status_code=404, detail="日报配置不存在")
            
            config_id = int(config_obj.id)  # type: ignore[arg-type]
            
            # 如果更新了 cron_expression 或启用任务，计算下次执行时间
            if 'cron_expression' in update_dict or update_dict.get('enabled') is True:
                cron_expr = update_dict.get('cron_expression', config_obj.cron_expression)
                
                if cron_expr:
                    try:
                        cron = croniter(cron_expr, datetime.now())
                        next_run = cron.get_next(datetime)
                        update_dict['next_run'] = next_run
                        services_logger.info(f"已计算下次执行时间：{next_run}")
                    except Exception as e:
                        services_logger.warning(f"计算下次执行时间失败：{e}")
            
            # 更新配置
            for key, value in update_dict.items():
                if hasattr(config_obj, key):
                    setattr(config_obj, key, value)  # type: ignore[arg-type]
            
            session.flush()
            final_enabled = bool(config_obj.enabled)  # type: ignore[arg-type]
        
        # 如果启用了任务，清理 Redis 中的旧状态
        if final_enabled:
            try:
                from src.storage.redis_client import get_redis_client
                redis_client = get_redis_client(db=2)
                redis_key = f"task:status:{config_id}"
                redis_client.delete(redis_key)
                services_logger.info(f"已清理任务 Redis 状态：{redis_key}")
            except Exception as e:
                services_logger.warning(f"清理 Redis 状态失败：{e}")
        
        # 同步 task_queue
        from src.storage.redis_task_queue import redis_task_queue
        
        if final_enabled:
            redis_task_queue.add_task(config_id, 'daily_report')
        else:
            redis_task_queue.remove_task(config_id, 'daily_report')
        
        return {
            'success': True,
            'message': '日报配置更新成功'
        }
    except HTTPException:
        raise
    except Exception as e:
        services_logger.error(f"更新日报配置失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/config/toggle", summary="启用/禁用日报任务")
async def toggle_daily_report(enabled: bool = Query(..., description="是否启用")):
    """启用或禁用日报任务"""
    try:
        config_id = None
        
        with db.session_scope() as session:
            config_obj = session.query(DailyReportConfig).first()
            
            if not config_obj:
                raise HTTPException(status_code=404, detail="日报配置不存在")
            
            config_obj.enabled = enabled  # type: ignore[arg-type]
            session.flush()
            config_id = int(config_obj.id)  # type: ignore[arg-type]
        
        # 如果启用了任务，清理 Redis 中的旧状态
        if enabled:
            try:
                from src.storage.redis_client import get_redis_client
                redis_client = get_redis_client(db=2)
                redis_key = f"task:status:{config_id}"
                redis_client.delete(redis_key)
                services_logger.info(f"已清理任务 Redis 状态：{redis_key}")
            except Exception as e:
                services_logger.warning(f"清理 Redis 状态失败：{e}")
        
        # 同步 task_queue
        from src.storage.redis_task_queue import redis_task_queue
        
        if enabled:
            redis_task_queue.add_task(config_id, 'daily_report')
        else:
            redis_task_queue.remove_task(config_id, 'daily_report')
        
        return {
            'success': True,
            'message': f'日报任务已{"启用" if enabled else "禁用"}'
        }
    except HTTPException:
        raise
    except Exception as e:
        services_logger.error(f"切换日报任务状态失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 日报管理 ====================

@router.get("/reports", summary="获取日报列表")
async def get_daily_reports(
    start_date: Optional[str] = Query(None, description="开始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="结束日期 (YYYY-MM-DD)"),
    status: Optional[str] = Query(None, description="状态"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """获取日报列表"""
    try:
        import json
        
        with db.session_scope() as session:
            query = session.query(DailyReport)
            
            # 筛选条件
            if start_date:
                query = query.filter(DailyReport.report_date >= start_date)
            if end_date:
                query = query.filter(DailyReport.report_date <= end_date)
            if status:
                query = query.filter(DailyReport.status == status)
            
            # 总数
            total = query.count()
            
            # 分页 - 按生成时间倒序排列
            reports = query.order_by(DailyReport.generated_at.desc())\
                          .offset((page - 1) * page_size)\
                          .limit(page_size)\
                          .all()
            
            # 转换数据，解析 config_snapshot
            data = []
            for report in reports:
                report_dict = report.to_dict()
                
                # 解析配置快照
                config_snapshot = {}
                if report.config_snapshot is not None:  # type: ignore[arg-type]
                    try:
                        if isinstance(report.config_snapshot, str):
                            config_snapshot = json.loads(report.config_snapshot)
                        else:
                            config_snapshot = report.config_snapshot
                    except:
                        config_snapshot = {}
                
                # 添加解析后的字段
                report_dict['sectors'] = config_snapshot.get('sectors', [])
                report_dict['stocks'] = config_snapshot.get('stocks', [])
                report_dict['kline_period'] = config_snapshot.get('kline_period', 'daily')
                report_dict['kline_pred_len'] = config_snapshot.get('kline_pred_len', 7)
                
                # 添加 content_length 字段
                report_dict['content_length'] = len(str(report.content)) if report.content is not None else 0  # type: ignore[arg-type]
                
                # 添加 generated_at 字段（生成时间）
                report_dict['created_at'] = report_dict.get('generated_at')
                
                data.append(report_dict)
            
            return {
                'success': True,
                'data': data,
                'total': total,
                'page': page,
                'page_size': page_size
            }
    except Exception as e:
        services_logger.error(f"获取日报列表失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/reports/{report_id}", summary="获取日报详情")
async def get_daily_report(report_id: int):
    """获取单条日报详情"""
    try:
        with db.session_scope() as session:
            report = session.query(DailyReport).filter(DailyReport.id == report_id).first()
            
            if not report:
                raise HTTPException(status_code=404, detail="日报不存在")
            
            report_dict = report.to_dict()
            
            # 添加 created_at 字段（生成时间）
            report_dict['created_at'] = report_dict.get('generated_at')
            
            return {
                'success': True,
                'data': report_dict
            }
    except HTTPException:
        raise
    except Exception as e:
        services_logger.error(f"获取日报详情失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/reports/{report_id}", summary="删除日报")
async def delete_daily_report(report_id: int):
    """删除指定的日报"""
    try:
        with db.session_scope() as session:
            report = session.query(DailyReport).filter(DailyReport.id == report_id).first()
            
            if not report:
                raise HTTPException(status_code=404, detail="日报不存在")
            
            # 直接删除数据
            session.delete(report)
            session.flush()
            
            services_logger.info(f"日报已删除：ID={report_id}, 日期={report.report_date}")
            
            return {
                'success': True,
                'message': '日报删除成功'
            }
    except HTTPException:
        raise
    except Exception as e:
        services_logger.error(f"删除日报失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate", summary="手动触发生成日报")
async def generate_daily_report():
    """手动触发生成日报"""
    try:
        import json
        from src.tasks.daily_report_task import DailyReportTask
        
        # 获取配置
        config_data = None
        config_id = None
        config_enabled = None
        
        with db.session_scope() as session:
            config_obj = session.query(DailyReportConfig).first()
            
            if not config_obj:
                raise HTTPException(status_code=404, detail="日报配置不存在")
            
            if not bool(config_obj.enabled):  # type: ignore[arg-type]
                raise HTTPException(status_code=400, detail="日报任务已禁用，请先启用")
            
            # 在 session 关闭前保存必要的数据
            config_data = config_obj.to_dict()
            config_id = int(config_obj.id)  # type: ignore[arg-type]
            config_enabled = bool(config_obj.enabled)  # type: ignore[arg-type]
        
        # 从 Redis 检查实时状态
        from src.storage.redis_client import get_redis_client
        redis_client = get_redis_client(db=2)
        redis_key = f"task:status:{config_id}"
        redis_data = redis_client.get(redis_key)
        
        if redis_data:
            try:
                status_info = json.loads(str(redis_data))
                # 如果显示 running，需要验证进程是否真的存在
                if status_info.get('status') == 'running':
                    pid = status_info.get('pid')
                    
                    if not pid:
                        # 没有进程 ID，清理残留状态
                        redis_client.delete(redis_key)
                        services_logger.warning(f"清理无进程 ID 的 running 状态：{redis_key}")
                    else:
                        # 验证进程是否存在
                        try:
                            import psutil
                            pid = int(pid)
                            if not psutil.pid_exists(pid):
                                # 进程不存在，清理残留状态
                                redis_client.delete(redis_key)
                                services_logger.warning(f"清理进程不存在的 running 状态：{redis_key} (PID={pid})")
                            else:
                                # 进程确实存在，确实是正在运行
                                raise HTTPException(status_code=400, detail="日报任务正在执行中")
                        except ImportError:
                            # psutil 未安装，回退到时间验证
                            from datetime import datetime, timedelta
                            last_run = status_info.get('last_run')
                            if last_run:
                                try:
                                    last_run_time = datetime.fromisoformat(last_run)
                                    if datetime.now() - last_run_time > timedelta(minutes=5):
                                        redis_client.delete(redis_key)
                                        services_logger.warning(f"清理超时的 running 状态：{redis_key}")
                                    else:
                                        raise HTTPException(status_code=400, detail="日报任务正在执行中")
                                except (ValueError, TypeError):
                                    redis_client.delete(redis_key)
                                    services_logger.warning(f"清理时间格式错误的状态：{redis_key}")
                            else:
                                redis_client.delete(redis_key)
                                services_logger.warning(f"清理无 last_run 的 running 状态：{redis_key}")
                        except Exception as e:
                            # 其他错误，保守处理，认为任务在运行
                            services_logger.error(f"验证进程失败：{e}")
                            raise HTTPException(status_code=400, detail="日报任务正在执行中")
                elif status_info.get('status') in ['failed', 'success']:
                    # 如果是失败或成功状态，且超过 1 小时，清理状态
                    last_run = status_info.get('last_run')
                    if last_run:
                        try:
                            from datetime import datetime, timedelta
                            last_run_time = datetime.fromisoformat(last_run)
                            if datetime.now() - last_run_time > timedelta(hours=1):
                                redis_client.delete(redis_key)
                                services_logger.info(f"清理旧的任务状态：{redis_key}")
                        except (ValueError, TypeError):
                            pass
            except json.JSONDecodeError:
                pass
        
        # 创建任务实例
        task = DailyReportTask(
            task_id=config_id,
            name="daily_report",
            config_data=config_data,
            enabled=config_enabled
        )
        
        # 异步执行任务
        import asyncio
        asyncio.create_task(task.execute())
        
        services_logger.info(f"手动触发日报生成任务：{config_id}")
        
        return {
            'success': True,
            'message': '日报生成任务已提交'
        }
    except HTTPException:
        raise
    except Exception as e:
        services_logger.error(f"手动触发生成日报失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 日志管理 ====================

@router.get("/logs", summary="获取执行日志列表")
async def get_daily_report_logs(
    status: Optional[str] = Query(None, description="状态"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量")
):
    """获取日报执行日志列表"""
    try:
        with db.session_scope() as session:
            query = session.query(DailyReportLog)
            
            if status:
                query = query.filter(DailyReportLog.status == status)
            
            total = query.count()
            
            logs = query.order_by(DailyReportLog.created_at.desc())\
                       .offset((page - 1) * page_size)\
                       .limit(page_size)\
                       .all()
            
            return {
                'success': True,
                'data': [log.to_dict() for log in logs],
                'total': total,
                'page': page,
                'page_size': page_size
            }
    except Exception as e:
        services_logger.error(f"获取执行日志列表失败：{e}")
        raise HTTPException(status_code=500, detail=str(e))
