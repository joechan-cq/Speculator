"""
Scrcpy Python Client
基于 scrcpy 协议实现的简化版 Python 客户端
用于获取 Android 设备屏幕流和控制设备
"""

import socket
import struct
import threading
import time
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
        self._server_conn = None       # 保持 scrcpy-server shell 连接存活
        self._server_drain: Optional[threading.Thread] = None
        self.video_width: int = 0
        self.video_height: int = 0
        self._stream_header_read: bool = False
        self._on_stream_error: Optional[Callable[[str], None]] = None
        
    def _check_server_alive(self) -> None:
        """诊断：打印服务器进程和 Unix socket 状态"""
        if self.device is None:
            return
        try:
            unix = self.device.shell("cat /proc/net/unix 2>/dev/null | grep scrcpy")
            print(f"[scrcpy] Unix socket：{unix.strip() or '（未找到 scrcpy socket）'}")
        except Exception as e:
            print(f"[scrcpy] unix socket 查询失败：{e}")
        try:
            logcat = self.device.shell("logcat -d -t 30 -s scrcpy:* *:F 2>/dev/null | tail -20")
            if logcat.strip():
                print(f"[scrcpy] logcat 最近错误：\n{logcat.strip()}")
        except Exception:
            pass

    def connect(self, max_size: int = 1280, max_fps: int = 25, bit_rate: int = 2_000_000) -> bool:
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
            sdk = self.device.shell("getprop ro.build.version.sdk").strip()
            android_ver = self.device.shell("getprop ro.build.version.release").strip()
            print(f"[scrcpy] 设备 Android {android_ver}（SDK {sdk}）")

            # 启动 scrcpy-server
            self._start_scrcpy_server(max_size, max_fps, bit_rate)
            
            # 建立视频流连接
            self._connect_video_stream()

            # 建立控制流连接
            self._connect_control_stream()

            # 诊断：检查服务器是否存活、socket 是否已关闭
            time.sleep(0.3)
            self._check_server_alive()

            # 探测视频 socket 状态（MSG_PEEK 不消费数据）
            try:
                self.video_socket.setblocking(False)  # type: ignore[union-attr]
                peek = self.video_socket.recv(1, socket.MSG_PEEK)  # type: ignore[union-attr]
                if peek:
                    print(f"[scrcpy] 视频 socket 已有数据（第一字节 0x{peek.hex()}），正常")
                else:
                    print(f"[scrcpy] 视频 socket 已被对端关闭（服务器崩溃？）")
            except BlockingIOError:
                print(f"[scrcpy] 视频 socket 暂无数据，等待流启动（正常）")
            except Exception as e:
                print(f"[scrcpy] 视频 socket peek 异常：{e}")
            finally:
                if self.video_socket:
                    self.video_socket.setblocking(True)

            # Read stream header synchronously so video_width/video_height are available
            # before start_video_stream() is called. Cannot use _recv_exact here because
            # self._running is still False; read directly from the socket instead.
            if self.video_socket:
                self.video_socket.setblocking(True)
                self.video_socket.settimeout(10.0)
                try:
                    raw = b""
                    while len(raw) < 77:
                        chunk = self.video_socket.recv(77 - len(raw))
                        if not chunk:
                            break
                        raw += chunk
                    if len(raw) == 77 and raw[0] == 0:
                        codec_id = raw[65:69].decode("ascii", errors="replace")
                        self.video_width = struct.unpack(">I", raw[69:73])[0]
                        self.video_height = struct.unpack(">I", raw[73:77])[0]
                        print(f"[scrcpy] 流头：{codec_id} {self.video_width}x{self.video_height}")
                        self._stream_header_read = True
                    else:
                        print(f"[scrcpy] 流头读取失败或状态异常（{len(raw)} bytes, status=0x{raw[:1].hex() if raw else 'None'}）")
                except Exception as e:
                    print(f"[scrcpy] 读取流头异常：{e}")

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
        
        # 唤醒屏幕（Android 14/15 锁屏时 MediaProjection 无法捕获画面）
        try:
            self.device.shell("input keyevent KEYCODE_WAKEUP")
            time.sleep(0.3)
        except Exception:
            pass

        # 推送 scrcpy-server 到设备
        print(f"推送 scrcpy-server 到设备...")
        self.device.sync.push(
            str(SCRCPY_SERVER_PATH),
            "/data/local/tmp/scrcpy-server.jar"
        )

        # 启动 scrcpy-server（3.x key=value 格式）
        cmd = [
            "CLASSPATH=/data/local/tmp/scrcpy-server.jar",
            "app_process",
            "/",
            "com.genymobile.scrcpy.Server",
            "3.1",
            "scid=0",
            "tunnel_forward=true",
            "video=true",
            "audio=false",
            "control=false",
            f"max_size={max_size}",
            f"max_fps={max_fps}",
            f"video_bit_rate={bit_rate}",
            "video_codec=h264",
            "cleanup=true",
        ]
        
        shell_cmd = " ".join(cmd)

        # 保存 stream 引用——丢弃会关闭底层 socket，导致设备端进程退出
        self._server_conn = self.device.shell(shell_cmd, stream=True)
        print(f"[scrcpy] shell 连接类型：{type(self._server_conn).__name__}, 属性：{[a for a in dir(self._server_conn) if not a.startswith('_')][:10]}")

        # 后台线程：实时逐行打印服务端输出，不等进程退出
        def _drain() -> None:
            conn = self._server_conn
            try:
                read = getattr(conn, 'read', None)
                if read is None:
                    if hasattr(conn, 'read_until_close'):
                        raw = conn.read_until_close()  # type: ignore[union-attr]
                        if raw:
                            text = raw.decode('utf-8', errors='replace') if isinstance(raw, bytes) else str(raw)
                            print(f"[scrcpy-server 完整输出]\n{text.strip()}")
                        else:
                            print("[scrcpy-server] 无输出（进程已退出或无 stdout）")
                    else:
                        print("[scrcpy] 警告：server 连接无可用读方法")
                    return
                # 给底层 socket 设 2s 超时，拔设备后不会永久阻塞
                try:
                    underlying = getattr(conn, 'conn', None)
                    if underlying and hasattr(underlying, 'settimeout'):
                        underlying.settimeout(2.0)
                except Exception:
                    pass
                buf = b""
                while True:
                    try:
                        data = read(4096)
                    except socket.timeout:
                        if not self._running:
                            break
                        continue
                    except Exception as e:
                        print(f"[scrcpy] drain read 异常：{e}")
                        break
                    if not data:
                        print("[scrcpy] server 输出流关闭")
                        break
                    buf += data
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        decoded = line.decode('utf-8', errors='replace').strip()
                        if decoded:
                            print(f"[scrcpy-server] {decoded}")
                if buf.strip():
                    print(f"[scrcpy-server] {buf.decode('utf-8', errors='replace').strip()}")
            except Exception as e:
                print(f"[scrcpy] drain 线程异常：{e}")

        self._server_drain = threading.Thread(target=_drain, daemon=True)
        self._server_drain.start()

        # 等待 scrcpy-server 在设备端完成初始化并开始监听
        print("[scrcpy] 等待服务器初始化（1s）...")
        time.sleep(1.0)
        print("[scrcpy] scrcpy-server 已启动")
    
    def _connect_video_stream(self):
        """建立视频流连接（转发到 localabstract:scrcpy_00000000，scid=0）"""
        if self.device is None:
            raise Exception("设备未初始化或未连接")

        # scrcpy 3.x 以 scid 作为后缀：scrcpy_{scid:08x}，scid=0 → scrcpy_00000000
        socket_name = "localabstract:scrcpy_00000000"
        print(f"[scrcpy] 建立端口转发 {socket_name} ...")
        local_port = self.device.forward_port(socket_name)
        self._scrcpy_local_port = local_port
        print(f"[scrcpy] 端口转发：127.0.0.1:{local_port} -> {socket_name}")

        self.video_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.video_socket.settimeout(5.0)
        try:
            self.video_socket.connect(("127.0.0.1", local_port))
            print(f"[scrcpy] 视频流 socket 连接成功")
        except Exception as e:
            print(f"[scrcpy] 视频流 socket 连接失败：{e}")
            raise

    def _connect_control_stream(self):
        """scrcpy 3.x 使用 control=false，不建立控制流连接"""
        self.control_socket = None
    
    def start_video_stream(self, callback: Callable):
        """
        启动视频流接收线程
        
        Args:
            callback: 帧回调函数，接收 (frame_data, width, height) 参数
        """
        self._frame_callback = callback
        self._video_thread = threading.Thread(target=self._receive_video_stream, daemon=True)
        self._video_thread.start()
        print("视频流接收线程已启动")  # callback signature: (nal_data: bytes, pts: int)
    
    def _recv_exact(self, n: int, timeout: float = 30.0) -> Optional[bytes]:
        """从 video_socket 精确读取 n 字节，超时或断开返回 None"""
        if self.video_socket is None:
            return None
        self.video_socket.settimeout(timeout)
        data = b""
        while len(data) < n and self._running and self.video_socket:
            try:
                chunk = self.video_socket.recv(n - len(data))
                if not chunk:
                    print(f"[scrcpy] 视频 socket 已断开，已读 {len(data)}/{n} 字节")
                    return None
                data += chunk
            except socket.timeout:
                print(f"[scrcpy] 等待帧超时（{timeout}s）")
                return None
            except Exception as e:
                print(f"[scrcpy] recv 异常：{e}")
                return None
        return data if len(data) == n else None

    def _receive_video_stream(self):
        """接收并解析视频流数据（scrcpy 3.x 包流，头部已在 connect() 中读取）"""
        if not self._stream_header_read:
            # Fallback: read header here if connect() didn't get to it
            status = self._recv_exact(1)
            if status is None or status[0] != 0:
                print(f"读取状态字节失败：{status}，视频流退出")
                return
            device_name_raw = self._recv_exact(64)
            if device_name_raw is None:
                return
            codec_info = self._recv_exact(12)
            if codec_info is None:
                return
            self.video_width = struct.unpack(">I", codec_info[4:8])[0]
            self.video_height = struct.unpack(">I", codec_info[8:12])[0]
            print(f"scrcpy 视频流（fallback）：{self.video_width}x{self.video_height}")

        while self._running and self.video_socket:
            try:
                # 2. 读取 8 字节 PTS+flags + 4 字节包大小
                meta = self._recv_exact(12)
                if meta is None:
                    print("视频流连接断开")
                    break
                pts_flags = struct.unpack(">Q", meta[:8])[0]
                packet_size = struct.unpack(">I", meta[8:12])[0]

                # bit63=config包(SPS/PPS)，透传给回调让前端 WebCodecs 配置解码器
                is_config = bool(pts_flags >> 63)
                is_key = bool((pts_flags >> 62) & 1)
                pts = pts_flags & ((1 << 62) - 1)

                if packet_size == 0:
                    continue

                # 3. 读取包数据
                packet_data = self._recv_exact(packet_size)
                if packet_data is None:
                    print("视频流读取包数据失败")
                    break

                if self._frame_callback:
                    self._frame_callback(packet_data, pts, is_config, is_key)

            except Exception as e:
                print(f"接收视频流错误：{e}")
                break

        if self._running and self._on_stream_error:
            self._on_stream_error("视频流连接断开")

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
            try: self.video_socket.close()
            except Exception: pass
            self.video_socket = None

        if self.control_socket:
            try: self.control_socket.close()
            except Exception: pass
            self.control_socket = None

        if self._server_conn:
            try:
                close = getattr(self._server_conn, 'close', None)
                if close: close()
            except Exception: pass
            self._server_conn = None

        if self._video_thread:
            self._video_thread.join(timeout=2.0)
            self._video_thread = None

        print("Scrcpy 连接已断开")