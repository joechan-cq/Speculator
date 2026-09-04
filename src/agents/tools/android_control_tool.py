"""
Android Control Tool
Android 设备控制工具 - 提供屏幕截图、点击、输入、滑动等操作能力

基于 src.executor.mobile_control 模块封装
"""

from typing import Any, Dict, Optional
from pathlib import Path
import time
import base64
import io

_SCREENSHOT_SAVE_DIR = Path(__file__).resolve().parents[3] / "data" / "screenshots"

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
            "截取当前屏幕，返回截图的 base64 编码。width=360 用于页面识别（默认）。ocr=true 时额外返回文字识别结果（归一化坐标）",
            "screenshot",
            {
                "width": {"type": "integer", "description": "截图宽度（像素）：360=页面识别", "default": 360, "enum": [360, 540]},
                "ocr": {"type": "boolean", "description": "是否对截图执行 OCR 文字识别(基于原图，而非缩放后的图片)，返回带归一化坐标的文字结果", "default": False},
                "save": {"type": "boolean", "description": "是否将截图保存到本地，返回文件名", "default": False},
                "delay": {"type": "number", "description": "截图前等待时间（秒），用于等待动画完成", "default": 0},
            },
            {
                "success": "截图是否成功",
                "width": "截图宽度（像素）",
                "height": "截图高度（像素）",
                "screenshot_base64": "截图的 base64 编码（JPEG 格式）",
                "ocr_results": "OCR 文字识别结果列表（仅 ocr=true 时返回）：[{text, score, box:[x1,y1,x2,y2]}]，坐标已归一化到 0-1",
                "saved_filename": "已保存的文件名（仅 save=true 时返回）"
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
            "clear_input",
            "清空当前输入框：将光标移至末尾后连续退格，适用于输入前需要先清除旧内容的场景",
            "clear_input",
            {
                "max_chars": {"type": "integer", "description": "最多退格次数（默认 100，覆盖绝大多数输入框）", "default": 100},
            },
            {"success": "操作是否成功"}
        ),
        (
            "hide_keyboard",
            "尝试隐藏软键盘（发送 KEYCODE_ESCAPE）。注意：此方法不可靠，部分设备或输入法可能无效。调用一次即可，失败时不要重试，直接继续后续操作",
            "hide_keyboard",
            {},
            {"success": "操作是否成功"}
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
            "launch_app",
            "启动指定 APP 并将其切换到前台；若已在前台则直接返回，不重复启动。叩富简投包名：com.tech.koufu，首次启动有约 5 秒广告，wait 参数控制等待时长。restart=true 时先 force-stop 再启动，用于 APP 卡死或需要冷启动的场景",
            "launch_app",
            {
                "package": {"type": "string", "description": "APP 包名", "default": "com.tech.koufu"},
                "wait": {"type": "number", "description": "启动后等待时间（秒），用于跳过启动广告", "default": 5.0},
                "restart": {"type": "boolean", "description": "是否先强制停止 APP 再启动（冷启动）", "default": False},
            },
            {"success": "是否成功", "was_already_open": "启动前是否已在前台（restart=true 时始终为 false）", "waited": "实际等待秒数"}
        ),
        (
            "kill_app",
            "强制停止指定 APP（等价于设置里的『强制停止』）。用于 APP 卡在异常页面、需要冷启动恢复的场景。叩富简投包名：com.tech.koufu",
            "kill_app",
            {
                "package": {"type": "string", "description": "APP 包名", "default": "com.tech.koufu"},
            },
            {"success": "是否成功"}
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
        logger.debug("AndroidControlTool 初始化完成")
        logger.debug(f"设备序列号：{self.device_serial or '自动检测'}")
    

    def _ensure_connected(self) -> bool:
        """
        确保设备已连接

        Returns:
            是否已连接
        """
        # 实时重读 config，避免使用初始化时的旧 serial（前端连接后会持久化新 serial）
        from config import get_config as _get_config, reload_config as _reload_config
        _reload_config()  # 强制重读 yaml，确保拿到前端最新写入的 serial
        latest_serial = _get_config().mobile_control.device.serial
        if latest_serial != self.device_serial:
            logger.info(f"检测到 config.serial 变更: {self.device_serial} → {latest_serial}，重连设备")
            self.device_serial = latest_serial
            if self.controller:
                try:
                    self.controller.disconnect()
                except Exception:
                    pass
                self.controller = None

        # serial 对应的 controller 已存在，直接复用，不重新创建
        if self.controller is not None:
            return True

        logger.info("设备未连接，正在建立连接...")
        result = self.connect()
        return result.get("success", False)
    
    def connect(self) -> Dict[str, Any]:
        """
        连接 Android 设备
        
        Returns:
            连接结果
        """
        try:
            logger.debug("正在连接 Android 设备...")
            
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
    
    def launch_app(self, package: str = "com.tech.koufu", wait: float = 5.0, restart: bool = False) -> Dict[str, Any]:
        """
        启动或切换到指定 APP

        Args:
            package: APP 包名
            wait: 启动后等待秒数（用于跳过启动广告）
            restart: 是否先强制停止 APP 再启动（冷启动）

        Returns:
            操作结果
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接"}

            assert self.controller is not None

            device = self.controller.client.device
            if device is None:
                return {"error": "ADB 设备未初始化"}

            if restart:
                logger.debug(f"restart=true，先强制停止 APP：{package}")
                device.shell(f"am force-stop {package}")
                already_open = False
            else:
                # 检查 APP 是否已在前台
                focus_output = device.shell("dumpsys window | grep mCurrentFocus")
                already_open = package in focus_output

            if already_open:
                logger.debug(f"APP {package} 已在前台，无需重新启动")
                return {"success": True, "was_already_open": True, "waited": 0}

            logger.debug(f"启动 APP：{package}")
            device.shell(f"monkey -p {package} -c android.intent.category.LAUNCHER 1")

            wait = float(wait)
            if wait > 0:
                logger.debug(f"等待 {wait} 秒（启动广告）...")
                time.sleep(wait)

            return {"success": True, "was_already_open": False, "waited": wait}

        except Exception as e:
            logger.error(f"启动 APP 失败：{e}")
            return {"error": f"启动失败：{str(e)}"}

    def kill_app(self, package: str = "com.tech.koufu") -> Dict[str, Any]:
        """
        强制停止指定 APP（force-stop）

        Args:
            package: APP 包名

        Returns:
            操作结果
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接"}

            assert self.controller is not None

            device = self.controller.client.device
            if device is None:
                return {"error": "ADB 设备未初始化"}

            logger.debug(f"强制停止 APP：{package}")
            device.shell(f"am force-stop {package}")
            return {"success": True}

        except Exception as e:
            logger.error(f"强制停止 APP 失败：{e}")
            return {"error": f"强制停止失败：{str(e)}"}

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
    
    def screenshot(self, save: bool = False, delay: float = 0, width: int = 360, ocr: bool = False) -> Dict[str, Any]:
        """
        截取当前屏幕，返回截图数据供 LLM 分析

        Args:
            save: 是否将截图保存到本地固定目录，返回文件名
            delay: 截图前等待时间（秒），用于等待动画完成
            width: 目标宽度（像素）；360 默认，540
            ocr: 是否对原图执行 OCR，返回归一化坐标的文字结果

        Returns:
            截图数据（包含 base64 编码，JPEG 格式；save=True 时含 saved_filename；ocr=True 时含 ocr_results）
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接，请先调用 connect 方法"}

            assert self.controller is not None, "设备控制器未初始化"

            delay = float(delay)
            if delay > 0:
                logger.info(f"等待 {delay} 秒后截图...")
                time.sleep(delay)

            logger.debug("正在截取屏幕...")

            screenshot = self.controller.get_screenshot()
            if screenshot is None:
                return {"error": "截图失败"}

            # OCR 在原图上执行（压缩前），坐标归一化到 0-1
            ocr_results = None
            if ocr:
                try:
                    import numpy as np
                    from src.ocr.ocr import perform_ocr
                    orig_w, orig_h = screenshot.width, screenshot.height
                    img_array = np.array(screenshot.convert("RGB"))
                    raw_results, _ = perform_ocr(img_array)
                    ocr_results = [
                        {
                            "text": item["text"],
                            "score": item["score"],
                            "box": [
                                round(item["box"][0] / orig_w, 4),
                                round(item["box"][1] / orig_h, 4),
                                round(item["box"][2] / orig_w, 4),
                                round(item["box"][3] / orig_h, 4),
                            ],
                        }
                        for item in raw_results
                    ]
                    logger.debug(f"OCR 完成，识别到 {len(ocr_results)} 个文字块")
                except Exception as e:
                    logger.error(f"OCR 失败：{e}")
                    ocr_results = []

            target_width = int(width) if width in (360, 540) else 360
            orig_size = f"{screenshot.width}x{screenshot.height}"
            if int(screenshot.width) > target_width:
                ratio = target_width / int(screenshot.width)
                target_height = int(int(screenshot.height) * ratio)
                screenshot = screenshot.resize((target_width, target_height), Resampling.LANCZOS)
                logger.info(f"截图已压缩: {orig_size} -> {screenshot.width}x{screenshot.height} ({target_width}p)")

            # 转换为 JPEG base64
            if screenshot.mode in ("RGBA", "P"):
                screenshot = screenshot.convert("RGB")
            buffered = io.BytesIO()
            screenshot.save(buffered, format="JPEG", quality=100)
            screenshot_base64 = base64.b64encode(buffered.getvalue()).decode('utf-8')

            result: Dict[str, Any] = {
                "success": True,
                "width": screenshot.width,
                "height": screenshot.height,
                "screenshot_base64": screenshot_base64
            }

            if ocr_results is not None:
                result["ocr_results"] = ocr_results

            if save:
                _SCREENSHOT_SAVE_DIR.mkdir(parents=True, exist_ok=True)
                filename = time.strftime("screenshot_%Y%m%d_%H%M%S.jpg")
                screenshot.save(_SCREENSHOT_SAVE_DIR / filename)
                result["saved_filename"] = filename
                logger.info(f"截图已保存：{filename}")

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
                logger.debug(f"百分比点击：({x}, {y})")
                self.controller.tap_by_percent(x, y)
                actual_x = int(self.controller.device_size[0] * x)
                actual_y = int(self.controller.device_size[1] * y)
            else:
                logger.debug(f"坐标点击：({x}, {y})")
                self.controller.client.tap(int(x), int(y))
                actual_x, actual_y = int(x), int(y)
            
            time.sleep(1.5)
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
            
            logger.debug(f"输入文本：{text}")
            self.controller.input_text_safe(text)
            
            time.sleep(1.5)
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
                logger.debug(f"百分比滑动：({x1}, {y1}) -> ({x2}, {y2})")
                self.controller.swipe_by_percent(x1, y1, x2, y2, duration)
            else:
                logger.debug(f"坐标滑动：({x1}, {y1}) -> ({x2}, {y2})")
                self.controller.client.swipe(int(x1), int(y1), int(x2), int(y2), duration)
            
            time.sleep(1.5)
            return {
                "success": True,
                "message": f"滑动完成：({x1}, {y1}) -> ({x2}, {y2})"
            }

        except Exception as e:
            logger.error(f"滑动操作失败：{e}")
            return {"error": f"滑动失败：{str(e)}"}
    
    def clear_input(self, max_chars: int = 20) -> Dict[str, Any]:
        """
        清空当前输入框

        Args:
            max_chars: 最多退格次数

        Returns:
            操作结果
        """
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接"}

            assert self.controller is not None, "设备控制器未初始化"

            logger.debug(f"清空输入框（最多退格 {max_chars} 次）")
            self.controller.clear_input(max_chars)

            return {"success": True, "message": f"已清空输入框（退格 {max_chars} 次）"}

        except Exception as e:
            logger.error(f"清空输入框失败：{e}")
            return {"error": f"清空失败：{str(e)}"}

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
            logger.debug(f"按下按键：{key_name}")
            
            if key == "back":
                self.controller.back()
            elif key == "home":
                self.controller.home()
            elif key == "recent":
                self.controller.recent_apps()
            else:
                return {"error": f"不支持的按键：{key}，支持的按键：{list(key_map.keys())}"}
            
            time.sleep(1.5)
            return {
                "success": True,
                "key": key,
                "message": f"已按下 {key_name}"
            }

        except Exception as e:
            logger.error(f"按键操作失败：{e}")
            return {"error": f"按键失败：{str(e)}"}
    
    def hide_keyboard(self) -> Dict[str, Any]:
        """隐藏软键盘"""
        try:
            if not self._ensure_connected():
                return {"error": "设备未连接"}

            assert self.controller is not None, "设备控制器未初始化"

            logger.debug("隐藏软键盘")
            self.controller.hide_keyboard()

            time.sleep(0.5)
            return {"success": True, "message": "已隐藏软键盘"}

        except Exception as e:
            logger.error(f"隐藏键盘失败：{e}")
            return {"error": f"隐藏键盘失败：{str(e)}"}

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
            logger.debug(f"等待 {seconds} 秒...")
            time.sleep(seconds)
            
            return {
                "success": True,
                "waited": seconds,
                "message": f"已等待 {seconds} 秒"
            }
            
        except Exception as e:
            logger.error(f"等待操作失败：{e}")
            return {"error": f"等待失败：{str(e)}"}
