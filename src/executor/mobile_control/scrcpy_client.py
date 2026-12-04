"""
Scrcpy Python Client — scrcpy 3.x protocol (tunnel_forward mode)

Connection sequence (tunnel_forward=true, audio=false, control=false):
  1. Push scrcpy-server.jar to device
  2. adb forward tcp:PORT localabstract:scrcpy_00000000
  3. Start server via adb shell (server listens on the Unix socket)
  4. Client connects to 127.0.0.1:PORT
  5. Read 77-byte stream header:
       [1]  dummy byte (always 0, sent because tunnel_forward=true)
       [64] device name (null-padded UTF-8)
       [4]  codec id (big-endian u32; H264 = 0x68323634)
       [4]  initial width (big-endian u32)
       [4]  initial height (big-endian u32)
  6. Receive packets in a loop:
       [8]  PTS + flags (big-endian u64; bit63=config, bit62=keyframe, bits0-61=PTS)
       [4]  packet size (big-endian u32)
       [N]  raw H.264 data (Annex-B format)
"""

from src.monitor.logger import get_logger

logger = get_logger("mobile_control")

import socket
import struct
import threading
import time
from pathlib import Path
from typing import Optional, Callable
from adbutils import adb

CURRENT_DIR = Path(__file__).parent
SCRCPY_SERVER_PATH = CURRENT_DIR / "libs" / "scrcpy-server"
SCRCPY_VERSION = "3.3.4"


class ScrcpyClient:
    """Scrcpy 客户端 — 负责启动服务端、建立连接、读取视频流"""

    def __init__(self, serial: Optional[str] = None):
        self.serial = serial
        self.device = None
        self.video_width: int = 0
        self.video_height: int = 0

        # Callback: (data: bytes, pts: int, is_config: bool, is_key: bool) -> None
        self._frame_callback: Optional[Callable] = None
        # Callback: (msg: str) -> None — called on stream error (not on clean stop)
        self._on_stream_error: Optional[Callable[[str], None]] = None

        self._video_socket: Optional[socket.socket] = None
        self._server_conn = None          # ADB shell stream (keeps server alive)
        self._server_drain: Optional[threading.Thread] = None
        self._video_thread: Optional[threading.Thread] = None
        self._shutdown = threading.Event()  # set to stop all threads
        self._frame_cb_err_count: int = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def connect(self, max_size: int = 1280, max_fps: int = 25,
                bit_rate: int = 2_000_000) -> bool:
        """Push server, start it, connect video socket, read stream header.

        Returns True on success. On failure cleans up and returns False.
        """
        try:
            self._shutdown.clear()
            self._get_device()
            self._push_and_start_server(max_size, max_fps, bit_rate)
            self._connect_video_socket()
            self._read_stream_header()
            return True
        except Exception as e:
            logger.error(f"[scrcpy] connect failed: {e}", exc_info=True)
            self._do_cleanup()
            return False

    def start_video_stream(self, callback: Callable) -> None:
        """Start background thread that reads video packets and calls callback."""
        self._frame_callback = callback
        self._video_thread = threading.Thread(
            target=self._video_loop, daemon=True, name="scrcpy-video"
        )
        self._video_thread.start()

    def disconnect(self) -> None:
        """Stop video thread and close all connections."""
        self._shutdown.set()
        self._do_cleanup()
        if self._video_thread:
            self._video_thread.join(timeout=3.0)
            self._video_thread = None
        logger.info("[scrcpy] disconnected")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_device(self) -> None:
        if self.serial:
            self.device = adb.device(serial=self.serial)
        else:
            devices = adb.device_list()
            if not devices:
                raise RuntimeError("No ADB device found")
            if len(devices) > 1:
                serials = ", ".join(str(d.serial) for d in devices if d.serial)
                raise RuntimeError(
                    f"检测到多台设备 [{serials}]，"
                    f"请在前端选择并连接设备，或在 config.yaml 中明确指定 mobile_control.device.serial"
                )
            self.device = devices[0]
        sdk = self.device.shell("getprop ro.build.version.sdk").strip()
        android = self.device.shell("getprop ro.build.version.release").strip()
        logger.info(f"[scrcpy] device {self.device.serial} — Android {android} (SDK {sdk})")

    def _push_and_start_server(self, max_size: int, max_fps: int,
                                bit_rate: int) -> None:
        if not SCRCPY_SERVER_PATH.exists():
            raise FileNotFoundError(f"scrcpy-server not found: {SCRCPY_SERVER_PATH}")
        assert self.device is not None

        # Wake screen so MediaProjection can capture
        try:
            self.device.shell("input keyevent KEYCODE_WAKEUP")
            time.sleep(0.3)
        except Exception:
            pass

        logger.info("[scrcpy] pushing scrcpy-server...")
        self.device.sync.push(str(SCRCPY_SERVER_PATH),
                               "/data/local/tmp/scrcpy-server.jar")

        cmd = " ".join([
            "CLASSPATH=/data/local/tmp/scrcpy-server.jar",
            "app_process /",
            f"com.genymobile.scrcpy.Server {SCRCPY_VERSION}",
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
        ])

        self._server_conn = self.device.shell(cmd, stream=True)
        logger.info("[scrcpy] server started, waiting for init...")
        time.sleep(1.0)

        # Drain thread: print server output; close video socket when server exits
        self._server_drain = threading.Thread(
            target=self._drain_server_output, daemon=True, name="scrcpy-drain"
        )
        self._server_drain.start()

    def _drain_server_output(self) -> None:
        """Read and print server stdout/stderr.

        When the server connection closes (device unplugged or server crashed)
        and we are NOT in a clean shutdown, close the video socket so the video
        thread unblocks immediately instead of waiting for a recv timeout.
        """
        conn = self._server_conn
        read = getattr(conn, "read", None)
        if read is None:
            return

        # Short socket timeout so we can react to _shutdown quickly
        try:
            underlying = getattr(conn, "conn", None)
            if underlying and hasattr(underlying, "settimeout"):
                underlying.settimeout(2.0)
        except Exception:
            pass

        buf = b""
        while not self._shutdown.is_set():
            try:
                data = read(4096)
            except Exception as e:
                if "timeout" in str(e).lower():
                    continue
                logger.error(f"[scrcpy] drain read error: {e}", exc_info=True)
                break
            if not data:
                logger.warning("[scrcpy] server connection closed")
                break
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                decoded = line.decode("utf-8", errors="replace").strip()
                if decoded:
                    logger.info(f"[scrcpy-server] {decoded}")

        if buf.strip():
            logger.info(f"[scrcpy-server] {buf.decode('utf-8', errors='replace').strip()}")

        # If the server exited while we're still supposed to be running,
        # close the video socket to unblock any pending recv in _video_loop.
        if not self._shutdown.is_set():
            logger.warning("[scrcpy] server exited unexpectedly — closing video socket")
            if self._video_socket:
                try:
                    self._video_socket.close()
                except Exception:
                    pass

    def _connect_video_socket(self) -> None:
        assert self.device is not None
        socket_name = "localabstract:scrcpy_00000000"  # scid=0 → 00000000
        local_port = self.device.forward_port(socket_name)
        logger.info(f"[scrcpy] ADB forward: 127.0.0.1:{local_port} → {socket_name}")

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5.0)
        sock.connect(("127.0.0.1", local_port))
        self._video_socket = sock
        logger.info("[scrcpy] video socket connected")

    def _read_stream_header(self) -> None:
        """Read the 77-byte stream header and populate video_width/height."""
        header = self._recv_exact(77, timeout=10.0)
        if header is None or len(header) != 77:
            raise RuntimeError(
                f"Stream header read failed ({len(header) if header else 0}/77 bytes)"
            )

        # dummy byte (should be 0 for success)
        dummy = header[0]
        if dummy != 0:
            logger.warning(f"[scrcpy] warning: unexpected dummy byte value 0x{dummy:02x}")

        device_name = header[1:65].rstrip(b"\x00").decode("utf-8", errors="replace")
        codec_id = struct.unpack(">I", header[65:69])[0]
        self.video_width = struct.unpack(">I", header[69:73])[0]
        self.video_height = struct.unpack(">I", header[73:77])[0]
        logger.info(
            f"[scrcpy] device='{device_name}' codec=0x{codec_id:08x} "
            f"size={self.video_width}x{self.video_height}"
        )

    def _recv_exact(self, n: int, timeout: float = 10.0) -> Optional[bytes]:
        """Read exactly n bytes from the video socket.

        Uses a short per-recv timeout (3s) so the loop regularly checks
        _shutdown. Returns None on EOF, timeout expiry with shutdown, or error.
        """
        if not self._video_socket:
            return None
        self._video_socket.settimeout(3.0)
        data = b""
        deadline = time.monotonic() + timeout
        while len(data) < n:
            if self._shutdown.is_set():
                return None
            if time.monotonic() > deadline:
                logger.warning(f"[scrcpy] _recv_exact timeout ({timeout}s), got {len(data)}/{n}")
                return None
            try:
                chunk = self._video_socket.recv(n - len(data))
                if not chunk:
                    return None  # EOF
                data += chunk
            except socket.timeout:
                continue  # check shutdown / deadline on next iteration
            except OSError:
                return None  # socket was closed (e.g. by drain thread or disconnect)
            except Exception as e:
                logger.error(f"[scrcpy] recv error: {e}", exc_info=True)
                return None
        return data

    def _video_loop(self) -> None:
        """Receive video packets until shutdown or stream error.

        Each packet: [8 bytes PTS+flags][4 bytes size][size bytes data]
        On clean shutdown: exits silently.
        On stream error: calls _on_stream_error before exiting.
        """
        while not self._shutdown.is_set():
            # --- read 12-byte frame header ---
            header = self._recv_exact(12, timeout=60.0)
            if header is None:
                break  # error or shutdown (checked below)

            pts_raw = struct.unpack(">Q", header[:8])[0]
            packet_size = struct.unpack(">I", header[8:12])[0]
            is_config = bool(pts_raw >> 63)
            is_key = bool((pts_raw >> 62) & 1)
            pts = pts_raw & ((1 << 62) - 1)

            if packet_size == 0:
                continue

            # --- read packet payload ---
            payload = self._recv_exact(packet_size, timeout=30.0)
            if payload is None:
                break  # error or shutdown

            if self._frame_callback:
                try:
                    self._frame_callback(payload, pts, is_config, is_key)
                except Exception as e:
                    # 热路径（约 25fps）：首次打完整 error+traceback，之后每 500 帧汇总一次 warning
                    self._frame_cb_err_count += 1
                    if self._frame_cb_err_count == 1:
                        logger.error(f"[scrcpy] frame callback error: {e}", exc_info=True)
                    elif self._frame_cb_err_count % 500 == 0:
                        logger.warning(
                            f"[scrcpy] frame callback 持续失败 累计={self._frame_cb_err_count} "
                            f"最近: {type(e).__name__}: {e}"
                        )

        # After the loop: distinguish clean stop from error
        if not self._shutdown.is_set() and self._on_stream_error:
            self._on_stream_error("视频流连接断开")

    def _do_cleanup(self) -> None:
        """Close sockets. Safe to call multiple times."""
        sock = self._video_socket
        if sock:
            self._video_socket = None
            try:
                sock.close()
            except Exception:
                pass

        conn = self._server_conn
        if conn:
            self._server_conn = None
            try:
                close = getattr(conn, "close", None)
                if close:
                    close()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # ADB control helpers (unchanged)
    # ------------------------------------------------------------------

    def get_screenshot(self):
        try:
            if self.device is None:
                raise RuntimeError("device not connected")
            return self.device.screenshot()
        except Exception as e:
            logger.error(f"[scrcpy] screenshot error: {e}", exc_info=True)
            return None

    def tap(self, x: int, y: int) -> None:
        try:
            assert self.device
            self.device.shell(f"input tap {x} {y}")
        except Exception as e:
            logger.error(f"[scrcpy] tap error: {e}", exc_info=True)

    def swipe(self, x1: int, y1: int, x2: int, y2: int,
              duration: int = 100) -> None:
        try:
            assert self.device
            self.device.shell(f"input swipe {x1} {y1} {x2} {y2} {duration}")
        except Exception as e:
            logger.error(f"[scrcpy] swipe error: {e}", exc_info=True)

    def press_key(self, keycode: int) -> None:
        try:
            assert self.device
            self.device.shell(f"input keyevent {keycode}")
        except Exception as e:
            logger.error(f"[scrcpy] press_key error: {e}", exc_info=True)

    def input_text(self, text: str) -> None:
        try:
            assert self.device
            self.device.shell(f"input text \"{text}\"")
        except Exception as e:
            logger.error(f"[scrcpy] input_text error: {e}", exc_info=True)
