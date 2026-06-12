"""
Android Control Tool
Android 设备控制工具 - 提供屏幕截图、点击、输入、滑动等操作能力

基于 src.executor.mobile_control 模块封装
"""

from typing import Any, Dict, Optional
import time
import base64
import io

from PIL.Image import Resampling

from ..base_tool import BaseTool
from ...executor.mobile_control.device_controller import DeviceController
from config import get_config

from src.monitor.logger import agent_logger as logger
config = get_config()


class AndroidControlTool(BaseTool):
    """
    Android 设备控制工具
    
    提供以下能力：
    - screenshot: 截取当前屏幕，返回 base64 图片数据
    - tap: 点击屏幕指定位置
    - input_text: 输入文本
    - swipe: 滑动屏幕
    - press_key: 发送系统按键
    - wait: 等待指定时间
    - connect/disconnect: 设备连接管理
    """
    
    name = "android_control"
    description = "控制 Android 设备，包括截图、点击、输入、滑动、按键等操作，用于自动化操作手机 APP"
    
    tools = [
        (
            "screenshot",
            "截取当前屏幕，返回截图的 base64 编码。截图后由 LLM 自行分析页面内容。默认等待 2 秒后截图以等待页面动画完成",
            "screenshot",
            {
                "save_path": {"type": "string", "description": "截图保存路径", "default": ""},
                "delay": {"type": "number", "description": "截图前等待时间（秒），用于等待动画完成", "default": 0},
            },
            {
                "success": "截图是否成功",
                "width": "截图宽度（像素）",
                "height": "截图高度（像素）",
                "screenshot_base64": "截图的 base64 编码（PNG 格式）"
            }
        ),
        (
            "tap",
            "点击屏幕指定坐标或百分比位置",
            "tap",
            {
                "x": {"type": "number", "description": "X 坐标对于屏幕宽度的百分比（0.0-1.0）"},
                "y": {"type": "number", "description": "Y 坐标对于屏幕高度的百分比（0.0-1.0）"},
            },
            {"success": "操作是否成功", "position": "实际点击位置"}
        ),
        (
            "input_text",
            "在当前位置输入文本",
            "input_text",
            {
                "text": {"type": "string", "description": "要输入的文本内容"},
            },
            {"success": "操作是否成功", "text": "输入的文本"}
        ),
        (
            "swipe",
            "滑动屏幕，支持百分比坐标",
            "swipe",
            {
                "x1": {"type": "number", "description": "起始 X 坐标（0.0-1.0 百分比）"},
                "y1": {"type": "number", "description": "起始 Y 坐标（0.0-1.0 百分比）"},
                "x2": {"type": "number", "description": "结束 X 坐标（0.0-1.0 百分比）"},
                "y2": {"type": "number", "description": "结束 Y 坐标（0.0-1.0 百分比）"},
                "duration": {"type": "integer", "description": "滑动持续时间（毫秒）", "default": 200},
                "use_percent": {"type": "boolean", "description": "是否使用百分比坐标", "default": True},
            },
            {"success": "操作是否成功"}
        ),
        (
            "press_key",
            "发送系统按键",
            "press_key",
            {
                "key": {"type": "string", "enum": ["back", "home", "recent"], "description": "按键名称"},
            },
            {"success": "操作是否成功", "key": "按下的键"}
        ),
        (
            "wait",
            "等待指定时间（秒）",
            "wait",
            {
                "seconds": {"type": "number", "description": "等待时间（秒）"},
            },
            {"waited": "实际等待时间"}
        ),
        (
            "connect",
            "连接 Android 设备",
            "connect",
            {},
            {"success": "连接是否成功", "device_size": "设备屏幕尺寸"}
        ),
        (
            "disconnect",
            "断开设备连接",
            "disconnect",
            {},
            {"success": "断开是否成功"}
        ),
    ]
    
    def __init__(self):
        """初始化 Android 设备控制工具"""
        self.controller: Optional[DeviceController] = None
        self.device_serial = config.mobile_control.device.serial
        self.scrcpy_config = config.mobile_control.scrcpy
        super().__init__()
    
    def _initialize(self):
        """初始化工具"""
        logger.info("AndroidControlTool 初始化完成")
        logger.info(f"设备序列号：{self.device_serial or '自动检测'}")
    

    def _ensure_connected(self) -> bool:
        """
        确保设备已连接
        
        Returns:
            是否已连接
        """
        if self.controller is None or not self.controller.connected:
            logger.warning("设备未连接，尝试自动连接...")
            result = self.connect()
            return result.get("success", False)
        return True
    
    def connect(self) -> Dict[str, Any]:
        """
        连接 Android 设备
        
        Returns:
            连接结果
        """
        try:
            logger.info("正在连接 Android 设备...")
            
            self.controller = DeviceController(serial=self.device_serial)
            
            if self.controller.connect():
                logger.info(f"设备连接成功，屏幕尺寸：{self.controller.device_size}")
                return {
                    "success": True,
                    "device_size": list(self.controller.device_size),
                    "message": "设备连接成功"
                }
            else:
                logger.error("设备连接失败")
                return {
                    "success": False,
                    "message": "设备连接失败，请检查 ADB 连接和设备状态"
                }
                
        except Exception as e:
            logger.error(f"连接设备异常：{e}")
            return {
                "success": False,
                "message": f"连接异常：{str(e)}"
            }
    
    def disconnect(self) -> Dict[str, Any]:
        """
        断开设备连接
        
        Returns:
            断开结果
        """
        try:
            if self.controller:
                self.controller.disconnect()
                logger.info("设备已断开连接")
                return {"success": True, "message": "设备已断开"}
            else:
                return {"success": True, "message": "设备未连接，无需断开"}
                
        except Exception as e:
            logger.error(f"断开连接异常：{e}")
            return {"success": False, "message": f"断开异常：{str(e)}"}
    
    def screenshot(self, save_path: Optional[str] = None, delay: float = 0) -> Dict[str, Any]:
        """
        截取当前屏幕，返回截图数据供 LLM 分析
        
        Args:
            save_path: 可选，截图保存路径
            delay: 截图前等待时间（秒），用于等待动画完成（默认不等待）
        
        Returns:
            截图数据（包含 base64 编码，压缩到 540p JPEG）
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接，请先调用 connect 方法"}

            assert self.controller is not None, "设备控制器未初始化"

            delay = float(delay)
            if delay > 0:
                logger.info(f"等待 {delay} 秒后截图...")
                time.sleep(delay)

            logger.info("正在截取屏幕...")

            screenshot = self.controller.get_screenshot()
            if screenshot is None:
                return {"error": "截图失败"}

            # 压缩到 540p 以节省 token
            target_width = 540
            orig_size = f"{screenshot.width}x{screenshot.height}"
            if int(screenshot.width) > target_width:
                ratio = target_width / int(screenshot.width)
                target_height = int(int(screenshot.height) * ratio)
                screenshot = screenshot.resize((target_width, target_height), Resampling.LANCZOS)
                logger.info(f"截图已压缩: {orig_size} -> {screenshot.width}x{screenshot.height} JPEG")

            # 转换为 JPEG base64
            if screenshot.mode in ("RGBA", "P"):
                screenshot = screenshot.convert("RGB")
            buffered = io.BytesIO()
            screenshot.save(buffered, format="JPEG", quality=100)
            screenshot_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')
            
            result = {
                "success": True,
                "width": screenshot.width,
                "height": screenshot.height,
                "screenshot_base64": screenshot_base64
            }
            
            if save_path:
                screenshot.save(save_path)
                result["saved_path"] = save_path
                logger.info(f"截图已保存到：{save_path}")
            
            return result
            
        except Exception as e:
            logger.error(f"截图失败：{e}")
            return {"error": f"截图失败：{str(e)}"}
    
    def tap(
        self,
        x: float,
        y: float,
        use_percent: bool = True
    ) -> Dict[str, Any]:
        """
        点击屏幕指定位置
        
        Args:
            x: X 坐标（像素）或百分比（0.0-1.0）
            y: Y 坐标（像素）或百分比（0.0-1.0）
            use_percent: 是否使用百分比坐标
        
        Returns:
            操作结果
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接"}
            
            assert self.controller is not None, "设备控制器未初始化"
            
            # 类型转换：LLM 可能返回字符串类型
            x = float(x)
            y = float(y)
            use_percent_bool = bool(use_percent) if isinstance(use_percent, str) else use_percent
            
            if use_percent_bool:
                logger.info(f"百分比点击：({x}, {y})")
                self.controller.tap_by_percent(x, y)
                actual_x = int(self.controller.device_size[0] * x)
                actual_y = int(self.controller.device_size[1] * y)
            else:
                logger.info(f"坐标点击：({x}, {y})")
                self.controller.client.tap(int(x), int(y))
                actual_x, actual_y = int(x), int(y)
            
            return {
                "success": True,
                "position": [actual_x, actual_y],
                "message": f"已点击位置 ({actual_x}, {actual_y})"
            }
            
        except Exception as e:
            logger.error(f"点击操作失败：{e}")
            return {"error": f"点击失败：{str(e)}"}
    
    def input_text(self, text: str) -> Dict[str, Any]:
        """
        输入文本
        
        Args:
            text: 要输入的文本
        
        Returns:
            操作结果
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接"}
            
            assert self.controller is not None, "设备控制器未初始化"
            
            logger.info(f"输入文本：{text}")
            self.controller.input_text_safe(text)
            
            return {
                "success": True,
                "text": text,
                "message": f"已输入文本：{text}"
            }
            
        except Exception as e:
            logger.error(f"输入文本失败：{e}")
            return {"error": f"输入失败：{str(e)}"}
    
    def swipe(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        duration: int = 200,
        use_percent: bool = True
    ) -> Dict[str, Any]:
        """
        滑动屏幕
        
        Args:
            x1, y1: 起始位置
            x2, y2: 结束位置
            duration: 滑动持续时间（毫秒）
            use_percent: 是否使用百分比坐标
        
        Returns:
            操作结果
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接"}
            
            assert self.controller is not None, "设备控制器未初始化"
            
            x1, y1, x2, y2 = float(x1), float(y1), float(x2), float(y2)
            duration = int(duration)
            if use_percent:
                logger.info(f"百分比滑动：({x1}, {y1}) -> ({x2}, {y2})")
                self.controller.swipe_by_percent(x1, y1, x2, y2, duration)
            else:
                logger.info(f"坐标滑动：({x1}, {y1}) -> ({x2}, {y2})")
                self.controller.client.swipe(int(x1), int(y1), int(x2), int(y2), duration)
            
            return {
                "success": True,
                "message": f"滑动完成：({x1}, {y1}) -> ({x2}, {y2})"
            }
            
        except Exception as e:
            logger.error(f"滑动操作失败：{e}")
            return {"error": f"滑动失败：{str(e)}"}
    
    def press_key(self, key: str) -> Dict[str, Any]:
        """
        发送系统按键
        
        Args:
            key: 按键名称（back/home/recent）
        
        Returns:
            操作结果
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接"}
            
            assert self.controller is not None, "设备控制器未初始化"
            
            key_map = {
                "back": "返回键",
                "home": "Home 键",
                "recent": "最近应用键"
            }
            
            key_name = key_map.get(key, key)
            logger.info(f"按下按键：{key_name}")
            
            if key == "back":
                self.controller.back()
            elif key == "home":
                self.controller.home()
            elif key == "recent":
                self.controller.recent_apps()
            else:
                return {"error": f"不支持的按键：{key}，支持的按键：{list(key_map.keys())}"}
            
            return {
                "success": True,
                "key": key,
                "message": f"已按下 {key_name}"
            }
            
        except Exception as e:
            logger.error(f"按键操作失败：{e}")
            return {"error": f"按键失败：{str(e)}"}
    
    def wait(self, seconds: float) -> Dict[str, Any]:
        """
        等待指定时间
        
        Args:
            seconds: 等待时间（秒）
        
        Returns:
            等待结果
        """
        try:
            seconds = float(seconds)
            logger.info(f"等待 {seconds} 秒...")
            time.sleep(seconds)
            
            return {
                "success": True,
                "waited": seconds,
                "message": f"已等待 {seconds} 秒"
            }
            
        except Exception as e:
            logger.error(f"等待操作失败：{e}")
            return {"error": f"等待失败：{str(e)}"}
