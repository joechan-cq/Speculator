"""
Scrcpy Python Client
基于 scrcpy 协议实现的简化版 Python 客户端
用于获取 Android 设备屏幕流和控制设备
"""

import socket
import struct
import threading
import os
from pathlib import Path
from typing import Optional, Callable
from adbutils import adb

# 获取 scrcpy-server 文件路径
CURRENT_DIR = Path(__file__).parent
SCRCPY_SERVER_PATH = CURRENT_DIR / "libs" / "scrcpy-server"


class ScrcpyClient:
    """Scrcpy 客户端核心类"""
    
    # Scrcpy 协议常量
    MESSAGE_TYPE_CLIPBOARD = 0
    MESSAGE_TYPE_GET_CLIPBOARD = 1
    
    # 控制消息类型
    CONTROL_MESSAGE_TYPE_INJECT_TOUCH = 2
    CONTROL_MESSAGE_TYPE_INJECT_KEYCODE = 3
    CONTROL_MESSAGE_TYPE_INJECT_TEXT = 4
    CONTROL_MESSAGE_TYPE_INJECT_SCROLL = 5
    
    def __init__(self, serial: Optional[str] = None):
        """
        初始化 Scrcpy 客户端
        
        Args:
            serial: 设备序列号，None 则使用第一个设备
        """
        self.serial = serial
        self.device = None
        self.video_socket: Optional[socket.socket] = None
        self.control_socket: Optional[socket.socket] = None
        self._running = False
        self._video_thread: Optional[threading.Thread] = None
        self._frame_callback: Optional[Callable] = None
        
    def connect(self, max_size: int = 1920, max_fps: int = 60, bit_rate: int = 8000000) -> bool:
        """
        连接到 Scrcpy 服务
        
        Args:
            max_size: 最大尺寸（宽或高的最大值）
            max_fps: 最大帧率
            bit_rate: 视频比特率
            
        Returns:
            连接是否成功
        """
        try:
            # 获取设备
            if self.serial:
                self.device = adb.device(serial=self.serial)
            else:
                devices = adb.device_list()
                if not devices:
                    print("未找到 Android 设备")
                    return False
                self.device = devices[0]
            
            print(f"连接到设备：{self.device.serial}")
            
            # 启动 scrcpy-server
            self._start_scrcpy_server(max_size, max_fps, bit_rate)
            
            # 建立视频流连接
            self._connect_video_stream()
            
            # 建立控制流连接
            self._connect_control_stream()
            
            self._running = True
            return True
            
        except Exception as e:
            print(f"连接失败：{e}")
            return False
    
    def _start_scrcpy_server(self, max_size: int, max_fps: int, bit_rate: int):
        """在 Android 设备上启动 scrcpy-server"""
        # 检查 scrcpy-server 文件是否存在
        if not SCRCPY_SERVER_PATH.exists():
            raise FileNotFoundError(
                f"未找到 scrcpy-server 文件：{SCRCPY_SERVER_PATH}\n"
                "请确保文件存在于 libs/ 目录下"
            )
            
        if self.device is None:
            raise Exception("设备未初始化或未连接")
        
        # 推送 scrcpy-server 到设备
        print(f"推送 scrcpy-server 到设备...")
        self.device.sync.push(
            str(SCRCPY_SERVER_PATH),
            "/data/local/tmp/scrcpy-server.jar"
        )
        
        # 启动 scrcpy-server
        cmd = [
            "CLASSPATH=/data/local/tmp/scrcpy-server.jar",
            "app_process",
            "/",
            "com.genymobile.scrcpy.ScrcpyServer",
            f"{max_size}",
            f"{max_fps}",
            f"{bit_rate}",
            "true",  # tunnel_forward
            "-",     # crop
            "true",  # send_frame_meta
            "false", # controlled_mode
            "false"  # display_ime
        ]
        
        shell_cmd = " ".join(cmd)
        self.device.shell(shell_cmd, stream=True)
        print("scrcpy-server 已启动")
    
    def _connect_video_stream(self):
        """建立视频流连接"""
        if self.device is None:
            raise Exception("设备未初始化或未连接")
        
        # 使用 ADB 建立本地转发
        local_port = self.device.forward_port(27183)
        
        self.video_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.video_socket.connect(("127.0.0.1", local_port))
        print(f"视频流连接成功：127.0.0.1:{local_port}")
    
    def _connect_control_stream(self):
        """建立控制流连接"""
        if self.device is None:
            raise Exception("设备未初始化或未连接")
        
        # 使用 ADB 建立本地转发
        local_port = self.device.forward_port(27184)
        
        self.control_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.control_socket.connect(("127.0.0.1", local_port))
        print(f"控制流连接成功：127.0.0.1:{local_port}")
    
    def start_video_stream(self, callback: Callable):
        """
        启动视频流接收线程
        
        Args:
            callback: 帧回调函数，接收 (frame_data, width, height) 参数
        """
        self._frame_callback = callback
        self._video_thread = threading.Thread(target=self._receive_video_stream, daemon=True)
        self._video_thread.start()
        print("视频流接收线程已启动")
    
    def _receive_video_stream(self):
        """接收视频流数据"""
        buffer = b""
        
        while self._running and self.video_socket:
            try:
                # 读取数据
                chunk = self.video_socket.recv(65536)
                if not chunk:
                    print("视频流连接断开")
                    break
                
                buffer += chunk
                
                # 解析 H.264/H.265 帧
                # 简化处理：每收到数据就回调
                if self._frame_callback and buffer:
                    # 这里需要 H.264/H.265 解码
                    # 可以使用 ffmpeg-python 或 opencv
                    self._frame_callback(buffer)
                    
            except Exception as e:
                print(f"接收视频流错误：{e}")
                break
    
    def get_screenshot(self):
        """
        获取屏幕截图
        
        Returns:
            PIL Image 对象，失败返回 None
        """
        try:
            if self.device is None:
                raise Exception("设备未初始化或未连接")
            
            # 直接使用 adb shell screencap 获取截图
            # adbutils 返回的是 PIL Image 对象
            screenshot = self.device.screenshot()
            return screenshot
        except Exception as e:
            print(f"获取截图失败：{e}")
            return None
    
    def press_keycode(self, keycode: int):
        """
        按下键盘按键（通过 adb shell）
        
        Args:
            keycode: Android KeyEvent 键码
        """
        try:
            if self.device is None:
                raise Exception("设备未初始化或未连接")
            
            self.device.shell(f"input keyevent {keycode}")
        except Exception as e:
            print(f"按键失败：{e}")
    
    def tap(self, x: int, y: int):
        """
        点击屏幕
        
        Args:
            x: X 坐标
            y: Y 坐标
        """
        try:
            if self.device is None:
                raise Exception("设备未初始化或未连接")
            
            # 优先使用 adb shell，更可靠
            self.device.shell(f"input tap {x} {y}")
        except Exception as e:
            print(f"点击失败：{e}")
            # 降级使用控制流
            if self.control_socket:
                try:
                    # 简化版触摸消息（不使用 scrcpy 协议）
                    pass
                except:
                    pass
    
    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration: int = 100):
        """
        滑动屏幕
        
        Args:
            x1, y1: 起始坐标
            x2, y2: 结束坐标
            duration: 滑动持续时间（毫秒）
        """
        try:
            if self.device is None:
                raise Exception("设备未初始化或未连接")
            
            self.device.shell(f"input swipe {x1} {y1} {x2} {y2} {duration}")
        except Exception as e:
            print(f"滑动失败：{e}")
    
    def input_text(self, text: str):
        """
        输入文本
        
        Args:
            text: 要输入的文本
        """
        try:
            if self.device is None:
                raise Exception("设备未初始化或未连接")
            
            self.device.shell(f"input text \"{text}\"")
        except Exception as e:
            print(f"输入文本失败：{e}")
    
    def press_key(self, keycode: int):
        """
        按下键盘按键
        
        Args:
            keycode: Android KeyEvent 键码
        """
        try:
            if self.device is None:
                raise Exception("设备未初始化或未连接")
            
            self.device.shell(f"input keyevent {keycode}")
        except Exception as e:
            print(f"按键失败：{e}")
    
    def disconnect(self):
        """断开连接"""
        self._running = False
        
        if self.video_socket:
            self.video_socket.close()
            self.video_socket = None
            
        if self.control_socket:
            self.control_socket.close()
            self.control_socket = None
        
        if self._video_thread:
            self._video_thread.join(timeout=2.0)
            self._video_thread = None
        
        print("Scrcpy 连接已断开")