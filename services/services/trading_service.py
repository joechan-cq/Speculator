"""
TradingService — 交易 Agent 后端单例

职责：
- 管理 ADB 设备列表和 scrcpy 连接
- 维护 Agent 运行生命周期
- 通过 Redis ring buffer 持久化日志（db=3，key=trading:logs，最多 500 条）
- 通过 Redis 持久化连接/运行状态（trading:state），支持页面刷新恢复
- 向 WebSocket 订阅者推送视频帧和日志
"""
import asyncio
import json
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any, Callable, cast

from src.storage.redis_client import get_redis_client

logger = logging.getLogger(__name__)

_REDIS_DB = 3
_LOG_KEY = "trading:logs"
_LOG_MAX = 500
_STATE_KEY = "trading:state"
_STATE_TTL = 86400


class TradingService:
    _instance: Optional["TradingService"] = None

    def __new__(cls) -> "TradingService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:  # type: ignore[has-type]
            return
        self._initialized = True
        self._redis = get_redis_client(db=_REDIS_DB)
        self._scrcpy_client: Optional[Any] = None
        self._agent_task: Optional[asyncio.Task] = None
        # Sync callbacks (called from background thread via call_soon_threadsafe)
        self._video_callbacks: List[Callable[[bytes], None]] = []
        # Cached keyframe: config (SPS+PPS) cached for prepending; combined replay packet for late subscribers
        self._last_config_packet: Optional[bytes] = None
        self._last_keyframe_packet: Optional[bytes] = None   # SPS+PPS+IDR combined
        self._video_width: int = 0
        self._video_height: int = 0
        # Async callbacks (called from event loop)
        self._log_callbacks: List[Callable[[Dict], Any]] = []
        self._video_error_callbacks: List[Callable[[str], None]] = []

    # ------------------------------------------------------------------
    # State helpers
    # ------------------------------------------------------------------

    def _load_state(self) -> Dict:
        try:
            raw = self._redis.get(_STATE_KEY)
            if raw:
                return json.loads(str(raw))
        except Exception:
            pass
        return {
            "device_serial": None,
            "device_connected": False,
            "service_running": False,
            "service_status": "idle",
            "current_symbol": None,
        }

    def _save_state(self, updates: Dict) -> None:
        state = self._load_state()
        state.update(updates)
        try:
            self._redis.set(_STATE_KEY, json.dumps(state), ex=_STATE_TTL)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Log ring buffer
    # ------------------------------------------------------------------

    def _push_log(self, log: Dict) -> None:
        try:
            self._redis.rpush(_LOG_KEY, json.dumps(log, ensure_ascii=False))
            self._redis.ltrim(_LOG_KEY, -_LOG_MAX, -1)
        except Exception:
            pass
        for cb in list(self._log_callbacks):
            try:
                asyncio.create_task(cb(log))
            except Exception:
                pass

    def get_logs(self) -> List[Dict]:
        try:
            items = cast(list, self._redis.lrange(_LOG_KEY, 0, -1))
            return [json.loads(str(item)) for item in items]
        except Exception:
            return []

    def clear_logs(self) -> None:
        try:
            self._redis.delete(_LOG_KEY)
        except Exception:
            pass

    def add_log_callback(self, cb: Callable[[Dict], Any]) -> None:
        self._log_callbacks.append(cb)

    def remove_log_callback(self, cb: Callable[[Dict], Any]) -> None:
        if cb in self._log_callbacks:
            self._log_callbacks.remove(cb)

    # ------------------------------------------------------------------
    # Video frame callbacks (called from background thread)
    # ------------------------------------------------------------------

    def add_video_callback(self, cb: Callable[[bytes], None]) -> None:
        self._video_callbacks.append(cb)

    def remove_video_callback(self, cb: Callable[[bytes], None]) -> None:
        if cb in self._video_callbacks:
            self._video_callbacks.remove(cb)

    def add_video_error_callback(self, cb: Callable[[str], None]) -> None:
        self._video_error_callbacks.append(cb)

    def remove_video_error_callback(self, cb: Callable[[str], None]) -> None:
        if cb in self._video_error_callbacks:
            self._video_error_callbacks.remove(cb)

    # ------------------------------------------------------------------
    # Device management
    # ------------------------------------------------------------------

    def list_devices(self) -> List[Dict]:
        try:
            from adbutils import adb
            devices = adb.device_list()
            result = []
            for d in devices:
                try:
                    state = str(d.get_state())
                except Exception:
                    state = "unknown"
                result.append({"serial": d.serial, "state": state})
            return result
        except Exception as e:
            logger.error(f"list_devices: {e}")
            return []

    async def connect_device(self, serial: str) -> Dict:
        try:
            from src.executor.mobile_control.scrcpy_client import ScrcpyClient
            if self._scrcpy_client:
                self._scrcpy_client.disconnect()
                self._scrcpy_client = None

            client = ScrcpyClient(serial=serial)
            ok: bool = await asyncio.to_thread(  # type: ignore[assignment]
                client.connect, 720, 25, 2_000_000
            )
            if not ok:
                return {"success": False, "error": "scrcpy 连接失败"}

            loop = asyncio.get_event_loop()

            self._video_width = client.video_width or 720
            self._video_height = client.video_height or 1280

            def on_frame(nal_data: bytes, _pts: int, is_config: bool = False, is_key: bool = False) -> None:
                if is_config:
                    self._last_config_packet = nal_data
                    return  # SPS+PPS is metadata, not a video frame
                if is_key and self._last_config_packet:
                    nal_data = self._last_config_packet + nal_data
                if is_key:
                    self._last_keyframe_packet = nal_data
                for cb in list(self._video_callbacks):
                    loop.call_soon_threadsafe(cb, nal_data)

            def on_stream_error(msg: str) -> None:
                self._push_log({
                    "time": datetime.now().isoformat(),
                    "type": "error",
                    "message": f"视频流异常：{msg}",
                })
                for cb in list(self._video_error_callbacks):
                    loop.call_soon_threadsafe(cb, msg)

            client._on_stream_error = on_stream_error
            client.start_video_stream(on_frame)

            self._scrcpy_client = client
            self._save_state({"device_serial": serial, "device_connected": True})
            self._push_log({
                "time": datetime.now().isoformat(),
                "type": "system",
                "message": f"设备已连接：{serial}",
            })
            return {"success": True, "serial": serial}
        except Exception as e:
            logger.error(f"connect_device: {e}")
            return {"success": False, "error": str(e)}

    def disconnect_device(self) -> None:
        if self._scrcpy_client:
            self._scrcpy_client.disconnect()
            self._scrcpy_client = None
        self._save_state({"device_serial": None, "device_connected": False})
        self._push_log({
            "time": datetime.now().isoformat(),
            "type": "system",
            "message": "设备已断开",
        })

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def get_status(self) -> Dict:
        state = self._load_state()
        state["wakeup_tasks"] = self._get_wakeup_tasks()
        return state

    def _get_wakeup_tasks(self) -> List[Dict]:
        try:
            from sqlalchemy import create_engine
            from sqlalchemy.orm import sessionmaker
            from src.agents.trading_agent.database.schedule_models import WakeupTask
            engine = create_engine("sqlite:///data/trading_agent.sqlite")
            Session = sessionmaker(bind=engine)
            with Session() as session:
                tasks = (
                    session.query(WakeupTask)
                    .filter(WakeupTask.status.in_(["pending", "running"]))
                    .order_by(WakeupTask.scheduled_time)
                    .all()
                )
                return [t.to_dict() for t in tasks]
        except Exception:
            return []

    # ------------------------------------------------------------------
    # Trading lifecycle
    # ------------------------------------------------------------------

    async def start_trading(self) -> Dict:
        state = self._load_state()
        if state.get("service_running"):
            return {"success": False, "error": "服务已在运行中"}

        self._save_state({
            "service_running": True,
            "service_status": "running",
        })
        self._push_log({
            "time": datetime.now().isoformat(),
            "type": "system",
            "message": "交易服务启动",
        })
        self._agent_task = asyncio.create_task(self._run_agent())

        from src.agents.trading_agent.wakeup_service import wakeup_service
        wakeup_service.llm_client = self._create_trading_llm_client()
        wakeup_service.start()

        return {"success": True}

    async def stop_trading(self) -> None:
        if self._agent_task and not self._agent_task.done():
            self._agent_task.cancel()
            try:
                await self._agent_task
            except asyncio.CancelledError:
                pass
        self._agent_task = None
        self._save_state({"service_running": False, "service_status": "idle"})
        self._push_log({
            "time": datetime.now().isoformat(),
            "type": "system",
            "message": "交易服务已停止",
        })

        from src.agents.trading_agent.wakeup_service import wakeup_service
        await wakeup_service.stop()

    def _create_trading_llm_client(self):
        """创建交易 Agent 专用 LLM 客户端"""
        from src.agents.llm_client import LLMClient
        from services.services.config_service import get_config_service
        cfg = get_config_service().get_trading_agent_llm_config()
        return LLMClient(
            api_key=cfg.get('api_key'),
            base_url=cfg.get('base_url', 'https://api.openai.com/v1'),
            model=cfg.get('model', 'gpt-3.5-turbo'),
            max_tokens=cfg.get('max_tokens', 15000),
            temperature=cfg.get('temperature', 0.2),
            timeout=cfg.get('timeout', 300),
        )

    async def _run_agent(self) -> None:
        try:
            from src.agents.trading_agent.trading_agent import TradingAgent
            agent = TradingAgent(llm_client=self._create_trading_llm_client())
            async for event in agent.analyze_and_trade(symbol=""):
                log_entry = self._event_to_log(event)
                if log_entry:
                    self._push_log(log_entry)
            self._save_state({"service_running": False, "service_status": "completed"})
            self._push_log({
                "time": datetime.now().isoformat(),
                "type": "system",
                "message": "Agent 执行完成",
            })
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"_run_agent error: {e}")
            self._save_state({"service_running": False, "service_status": "error"})
            self._push_log({
                "time": datetime.now().isoformat(),
                "type": "error",
                "message": f"Agent 执行异常：{e}",
            })

    def _event_to_log(self, event: Dict) -> Optional[Dict]:
        t = event.get("type", "")
        now = datetime.now().isoformat()
        if t == "thinking":
            return {"time": now, "type": "thinking", "message": event.get("message", event.get("content", ""))}
        if t in ("tool_call", "tool_use"):
            name = event.get("tool", event.get("name", ""))
            args = event.get("args", event.get("input", {}))
            args_str = json.dumps(args, ensure_ascii=False)[:300] if args else ""
            return {"time": now, "type": "tool", "message": f"{name}: {args_str}"}
        if t == "tool_result":
            content = str(event.get("content", ""))[:300]
            return {"time": now, "type": "tool", "message": f"[tool result] {content}"}
        if t == "decision":
            return {"time": now, "type": "decision", "message": event.get("content", str(event))}
        if t == "risk":
            return {"time": now, "type": "risk", "message": event.get("content", str(event))}
        if t in ("start", "warning"):
            return {"time": now, "type": "system", "message": event.get("message", "")}
        if t == "end":
            ok = event.get("success", True)
            msg = event.get("message", "完成")
            return {"time": now, "type": "system" if ok else "error", "message": msg}
        if t == "error":
            return {"time": now, "type": "error", "message": event.get("message", str(event))}
        return None

    # ------------------------------------------------------------------
    # History management
    # ------------------------------------------------------------------

    def clear_history(self, scope: str = "logs") -> Dict:
        """scope: logs | decisions | all"""
        try:
            if scope in ("logs", "all"):
                self.clear_logs()

            if scope in ("decisions", "all"):
                from sqlalchemy import create_engine
                from sqlalchemy.orm import sessionmaker
                from src.agents.trading_agent.database.models import (
                    Decision, OrderStatus, RiskValidation, KeyEvent,
                    PnlSnapshot, PnlPosition,
                )
                from src.agents.trading_agent.database.schedule_models import WakeupTask
                engine = create_engine("sqlite:///data/trading_agent.sqlite")
                Session = sessionmaker(bind=engine)
                with Session() as session:
                    if scope == "decisions":
                        session.query(OrderStatus).delete()
                        session.query(RiskValidation).delete()
                        session.query(KeyEvent).delete()
                        session.query(Decision).delete()
                    else:  # all
                        for model in [OrderStatus, RiskValidation, KeyEvent,
                                      PnlPosition, PnlSnapshot, Decision, WakeupTask]:
                            session.query(model).delete()
                    session.commit()
            return {"success": True}
        except Exception as e:
            logger.error(f"clear_history: {e}")
            return {"success": False, "error": str(e)}


def get_trading_service() -> TradingService:
    return TradingService()
