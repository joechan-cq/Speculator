"""
Agent 日志服务
从数据库读取 Agent 会话记录，供 API 层使用
"""

from typing import Dict, List, Optional, Any
import logging
import json
from datetime import datetime, timedelta

from src.monitor.logger import get_services_logger

logger = get_services_logger()


class AgentLogService:
    """Agent 日志服务（基于数据库）"""

    # ------------------------------------------------------------------ #
    #  会话列表                                                            #
    # ------------------------------------------------------------------ #

    def get_sessions(self, date: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取会话列表，格式与原来保持一致，额外增加 token 字段。

        Returns 每行：
          session_id, start_time, end_time, input, iterations, tools_used,
          has_error, agent_name, prompt_tokens, completion_tokens, total_tokens
        """
        try:
            from config import get_config
            from src.storage.sqlalchemy_db import get_database
            from src.storage.agent_session import AgentSessionLog

            db = get_database(get_config().database.path)
            with db.session_scope() as session:
                q = session.query(AgentSessionLog)
                if date:
                    try:
                        day_start = datetime.strptime(date, "%Y-%m-%d")
                        day_end = day_start + timedelta(days=1)
                        q = q.filter(
                            AgentSessionLog.created_at >= day_start,
                            AgentSessionLog.created_at < day_end,
                        )
                    except ValueError:
                        pass
                rows = q.order_by(AgentSessionLog.created_at.desc()).all()
                return [self._session_row(r) for r in rows]
        except Exception as e:
            logger.error(f"get_sessions failed: {e}")
            return []

    def _session_row(self, r) -> Dict[str, Any]:
        return {
            "session_id": r.session_id,
            "start_time": r.created_at.isoformat() if r.created_at else "",
            "end_time": r.ended_at.isoformat() if r.ended_at else None,
            "input": r.initial_prompt or "",
            "iterations": r.iterations or 0,
            "tools_used": r.tools_used or 0,
            "has_error": r.status == "failed",
            "agent_name": r.agent_name or "",
            "prompt_tokens": r.prompt_tokens or 0,
            "completion_tokens": r.completion_tokens or 0,
            "total_tokens": r.total_tokens or 0,
        }

    # ------------------------------------------------------------------ #
    #  会话详情                                                            #
    # ------------------------------------------------------------------ #

    def get_session_detail(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        获取会话详情，格式与原来保持一致，额外增加 events 和 token 字段。

        Returns:
          session_id, user_input, ai_response, tool_calls, iterations,
          has_error, events, prompt_tokens, completion_tokens, total_tokens
        """
        try:
            from config import get_config
            from src.storage.sqlalchemy_db import get_database
            from src.storage.agent_session import AgentSessionLog, AgentSessionEvent

            db = get_database(get_config().database.path)
            with db.session_scope() as session:
                log = (
                    session.query(AgentSessionLog)
                    .filter(AgentSessionLog.session_id == session_id)
                    .first()
                )
                if not log:
                    return None

                events = (
                    session.query(AgentSessionEvent)
                    .filter(AgentSessionEvent.session_id == session_id)
                    .order_by(AgentSessionEvent.created_at)
                    .all()
                )

                # Parse events into structured fields
                user_input = ""
                ai_response = ""
                tool_calls: List[Dict[str, Any]] = []
                event_list: List[Dict[str, Any]] = []

                for ev in events:
                    event_list.append(ev.to_dict())

                    if ev.event_type == "user_input":
                        user_input = ev.content or ""

                    elif ev.event_type == "ai_response":
                        ai_response = ev.content or ""

                    elif ev.event_type == "tool_call":
                        try:
                            data = json.loads(ev.content or "{}")
                            tool_calls.append({
                                "tool": data.get("tool", ""),
                                "arguments": json.dumps(data.get("arguments", {}), ensure_ascii=False),
                                "result": None,
                                "timestamp": ev.created_at.isoformat() if ev.created_at else "",
                                "iteration": ev.iteration,
                            })
                        except Exception:
                            pass

                    elif ev.event_type == "tool_result":
                        try:
                            data = json.loads(ev.content or "{}")
                            # Attach result to the matching tool_call entry (last one with same tool name)
                            tool_name = data.get("tool", "")
                            for tc in reversed(tool_calls):
                                if tc["tool"] == tool_name and tc["result"] is None:
                                    if data.get("success"):
                                        tc["result"] = data.get("result", "")
                                    else:
                                        tc["result"] = f"[ERROR] {data.get('error', '')}"
                                    break
                        except Exception:
                            pass

                return {
                    "session_id": log.session_id,
                    "agent_name": log.agent_name or "",
                    "user_input": user_input,
                    "ai_response": ai_response,
                    "tool_calls": tool_calls,
                    "iterations": log.iterations or 0,
                    "has_error": log.status == "failed",
                    "start_time": log.created_at.isoformat() if log.created_at else "",
                    "end_time": log.ended_at.isoformat() if log.ended_at else None,
                    "prompt_tokens": log.prompt_tokens or 0,
                    "completion_tokens": log.completion_tokens or 0,
                    "total_tokens": log.total_tokens or 0,
                    "events": event_list,
                }
        except Exception as e:
            logger.error(f"get_session_detail failed session={session_id}: {e}")
            return None

    # ------------------------------------------------------------------ #
    #  统计                                                                #
    # ------------------------------------------------------------------ #

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        try:
            from config import get_config
            from src.storage.sqlalchemy_db import get_database
            from src.storage.agent_session import AgentSessionLog

            db = get_database(get_config().database.path)
            with db.session_scope() as session:
                rows = session.query(AgentSessionLog).all()

            total_sessions = len(rows)
            total_tools_used = sum(r.tools_used or 0 for r in rows)
            total_iterations = sum(r.iterations or 0 for r in rows)
            error_sessions = sum(1 for r in rows if r.status == "failed")
            total_prompt_tokens = sum(r.prompt_tokens or 0 for r in rows)
            total_completion_tokens = sum(r.completion_tokens or 0 for r in rows)
            total_tokens = sum(r.total_tokens or 0 for r in rows)

            daily_stats: Dict[str, Any] = {}
            for r in rows:
                date = r.created_at.strftime("%Y-%m-%d") if r.created_at else "unknown"
                if date not in daily_stats:
                    daily_stats[date] = {"sessions": 0, "tools_used": 0, "errors": 0, "total_tokens": 0}
                daily_stats[date]["sessions"] += 1
                daily_stats[date]["tools_used"] += r.tools_used or 0
                daily_stats[date]["total_tokens"] += r.total_tokens or 0
                if r.status == "failed":
                    daily_stats[date]["errors"] += 1

            return {
                "total_sessions": total_sessions,
                "total_tools_used": total_tools_used,
                "total_iterations": total_iterations,
                "error_sessions": error_sessions,
                "success_rate": (total_sessions - error_sessions) / total_sessions * 100 if total_sessions > 0 else 0,
                "avg_tools_per_session": total_tools_used / total_sessions if total_sessions > 0 else 0,
                "avg_iterations_per_session": total_iterations / total_sessions if total_sessions > 0 else 0,
                "total_prompt_tokens": total_prompt_tokens,
                "total_completion_tokens": total_completion_tokens,
                "total_tokens": total_tokens,
                "daily_stats": daily_stats,
            }
        except Exception as e:
            logger.error(f"get_stats failed: {e}")
            return {
                "total_sessions": 0, "total_tools_used": 0, "total_iterations": 0,
                "error_sessions": 0, "success_rate": 0,
                "avg_tools_per_session": 0, "avg_iterations_per_session": 0,
                "total_prompt_tokens": 0, "total_completion_tokens": 0, "total_tokens": 0,
                "daily_stats": {},
            }


# 全局实例
agent_log_service = AgentLogService()
