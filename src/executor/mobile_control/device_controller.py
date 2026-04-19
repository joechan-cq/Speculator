"""
Android 设备控制器
基于 ScrcpyClient 封装的交易场景专用控制器
"""

from typing import Optional, Tuple, Dict, Any
from PIL import Image
import numpy as np
import io

from .scrcpy_client import ScrcpyClient


class DeviceController:
    """Android 设备控制器 - 交易场景封装"""
    
    def __init__(self, serial: Optional[str] = None):
        """
        初始化设备控制器
        
        Args:
            serial: 设备序列号
        """
        self.client = ScrcpyClient(serial)
        self.device_size: Tuple[int, int] = (0, 0)
        self.connected = False
        
    def connect(self) -> bool:
        """
        连接设备并获取设备信息
        
        Returns:
            连接是否成功
        """
        if not self.client.connect():
            return False
        
        # 获取设备屏幕尺寸
        self.device_size = self._get_device_size()
        self.connected = True
        
        print(f"设备屏幕尺寸：{self.device_size[0]}x{self.device_size[1]}")
        return True
    
    def _get_device_size(self) -> Tuple[int, int]:
        """获取设备屏幕尺寸"""
        try:
            # 通过 adb shell wm size 获取屏幕尺寸
            output = self.client.device.shell("wm size")
            # 解析 "Physical size: 1080x2400"
            if "Physical size:" in output:
                size_str = output.split(":")[1].strip()
                width, height = map(int, size_str.split("x"))
                return (width, height)
        except Exception as e:
            print(f"获取设备尺寸失败：{e}")
        
        # 默认尺寸
        return (1080, 2400)
    
    def get_screenshot(self) -> Optional[Image.Image]:
        """
        获取屏幕截图（PIL Image 格式）
        
        Returns:
            PIL Image 对象，失败返回 None
        """
        try:
            # client.get_screenshot() 直接返回 PIL Image
            return self.client.get_screenshot()
        except Exception as e:
            print(f"获取截图失败：{e}")
        
        return None
    
    def get_screenshot_array(self) -> Optional[np.ndarray]:
        """
        获取屏幕截图（NumPy 数组格式）
        
        Returns:
            RGB NumPy 数组，失败返回 None
        """
        img = self.get_screenshot()
        if img:
            return np.array(img)
        return None
    
    def tap_by_percent(self, x_percent: float, y_percent: float):
        """
        按百分比点击屏幕
        
        Args:
            x_percent: X 轴百分比 (0.0-1.0)
            y_percent: Y 轴百分比 (0.0-1.0)
        """
        if not self.connected:
            print("设备未连接")
            return
        
        x = int(self.device_size[0] * x_percent)
        y = int(self.device_size[1] * y_percent)
        self.client.tap(x, y)
        print(f"点击位置：({x}, {y}) - 百分比：({x_percent}, {y_percent})")
    
    def swipe_by_percent(self, x1_percent: float, y1_percent: float, 
                         x2_percent: float, y2_percent: float, 
                         duration: int = 200):
        """
        按百分比滑动屏幕
        
        Args:
            x1_percent, y1_percent: 起始位置百分比
            x2_percent, y2_percent: 结束位置百分比
            duration: 滑动持续时间（毫秒）
        """
        if not self.connected:
            print("设备未连接")
            return
        
        x1 = int(self.device_size[0] * x1_percent)
        y1 = int(self.device_size[1] * y1_percent)
        x2 = int(self.device_size[0] * x2_percent)
        y2 = int(self.device_size[1] * y2_percent)
        
        self.client.swipe(x1, y1, x2, y2, duration)
        print(f"滑动：({x1}, {y1}) -> ({x2}, {y2})")
    
    def find_element_by_template(self, template_image: str, 
                                  threshold: float = 0.8) -> Optional[Tuple[int, int]]:
        """
        通过模板图片查找元素位置
        
        Args:
            template_image: 模板图片路径
            threshold: 匹配阈值
            
        Returns:
            匹配到的中心点坐标 (x, y)，未找到返回 None
        """
        try:
            import cv2
            
            # 获取当前截图
            screenshot = self.get_screenshot_array()
            if screenshot is None:
                return None
            
            # 读取模板图片
            template = cv2.imread(template_image)
            if template is None:
                print(f"无法读取模板图片：{template_image}")
                return None
            
            # 模板匹配
            result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
            
            if max_val >= threshold:
                # 计算中心点
                h, w = template.shape[:2]
                center_x = max_loc[0] + w // 2
                center_y = max_loc[1] + h // 2
                print(f"找到匹配元素：({center_x}, {center_y}), 匹配度：{max_val:.2f}")
                return (center_x, center_y)
            
            print(f"未找到匹配元素，最高匹配度：{max_val:.2f}")
            return None
            
        except Exception as e:
            print(f"模板匹配失败：{e}")
            return None
    
    def tap_element(self, element_pos: Tuple[int, int]):
        """
        点击指定元素
        
        Args:
            element_pos: 元素坐标 (x, y)
        """
        if element_pos:
            self.client.tap(element_pos[0], element_pos[1])
    
    def find_and_tap(self, template_image: str, threshold: float = 0.8) -> bool:
        """
        查找并点击元素
        
        Args:
            template_image: 模板图片路径
            threshold: 匹配阈值
            
        Returns:
            是否找到并点击成功
        """
        pos = self.find_element_by_template(template_image, threshold)
        if pos:
            self.tap_element(pos)
            return True
        return False
    
    def scroll_up(self, pages: int = 1):
        """
        向上滑动（翻页）
        
        Args:
            pages: 滑动页数
        """
        for _ in range(pages):
            self.swipe_by_percent(0.5, 0.7, 0.5, 0.3, duration=300)
    
    def scroll_down(self, pages: int = 1):
        """
        向下滑动（翻页）
        
        Args:
            pages: 滑动页数
        """
        for _ in range(pages):
            self.swipe_by_percent(0.5, 0.3, 0.5, 0.7, duration=300)
    
    def input_text_safe(self, text: str):
        """
        安全输入文本（处理特殊字符）
        
        Args:
            text: 要输入的文本
        """
        # 转义特殊字符
        escaped_text = text.replace('"', '\\"').replace(' ', '%s')
        self.client.input_text(escaped_text)
    
    def back(self):
        """返回操作"""
        self.client.press_keycode(4)  # KEYCODE_BACK
    
    def home(self):
        """Home 键"""
        self.client.press_keycode(3)  # KEYCODE_HOME
    
    def recent_apps(self):
        """最近应用"""
        self.client.press_keycode(187)  # KEYCODE_APP_SWITCH
    
    def disconnect(self):
        """断开连接"""
        self.client.disconnect()
        self.connected = False


# 交易场景专用控制器
class TradingController(DeviceController):
    """交易场景控制器 - 封装交易 APP 常用操作"""
    
    def __init__(self, serial: Optional[str] = None, app_package: str = ""):
        """
        初始化交易控制器
        
        Args:
            serial: 设备序列号
            app_package: 交易 APP 包名
        """
        super().__init__(serial)
        self.app_package = app_package
        
    def launch_app(self):
        """启动交易 APP"""
        if self.app_package:
            self.client.device.shell(f"monkey -p {self.app_package} -c android.intent.category.LAUNCHER 1")
            print(f"启动应用：{self.app_package}")
    
    def close_app(self):
        """关闭交易 APP"""
        if self.app_package:
            self.client.device.shell(f"am force-stop {self.app_package}")
            print(f"关闭应用：{self.app_package}")
    
    def refresh(self):
        """刷新页面（下拉刷新）"""
        self.swipe_by_percent(0.5, 0.2, 0.5, 0.8, duration=500)
        print("执行下拉刷新")
    
    def buy_stock(self, stock_code: str, price: float, quantity: int):
        """
        买入股票（需要模板图片支持）
        
        Args:
            stock_code: 股票代码
            price: 买入价格
            quantity: 买入数量
        """
        # 这是一个示例方法，实际使用需要配合模板图片
        print(f"买入：{stock_code}, 价格：{price}, 数量：{quantity}")
        # TODO: 实现具体的 UI 操作流程
    
    def sell_stock(self, stock_code: str, price: float, quantity: int):
        """
        卖出股票
        
        Args:
            stock_code: 股票代码
            price: 卖出价格
            quantity: 卖出数量
        """
        print(f"卖出：{stock_code}, 价格：{price}, 数量：{quantity}")
        # TODO: 实现具体的 UI 操作流程
    
    def get_stock_price(self, stock_code: str) -> Optional[float]:
        """
        获取股票当前价格（通过 OCR 识别）
        
        Args:
            stock_code: 股票代码
            
        Returns:
            股票价格，失败返回 None
        """
        # TODO: 实现 OCR 识别
        print(f"获取股票价格：{stock_code}")
        return None


if __name__ == "__main__":
    # 使用示例
    controller = TradingController(app_package="com.example.trading")
    
    if controller.connect():
        # 启动 APP
        controller.launch_app()
        
        # 获取截图
        screenshot = controller.get_screenshot()
        if screenshot:
            screenshot.save("trading_app.png")
            print("交易 APP 截图已保存")
        
        # 刷新页面
        controller.refresh()
        
        # 断开连接
        controller.disconnect()
