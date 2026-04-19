# Mobile Control 模块 - Android 设备控制

基于 scrcpy 协议的 Android 设备控制模块，支持屏幕截图、触摸滑动、文本输入等操作。

## 模块结构

```
src/executor/mobile_control/
├── __init__.py              # 模块入口
├── scrcpy_client.py         # Scrcpy 核心客户端
├── device_controller.py     # 设备控制器（高级封装）
└── tests/                   # 测试文件目录
    ├── __init__.py
    └── test_connection.py   # 设备连接测试
```

## 依赖安装

### 1. Python 依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 Android 设备

```bash
# 确保设备已开启 USB 调试模式
# 查看连接的设备
adb devices

# 无线连接（可选）
adb connect <设备 IP>:5555
```

## API 示例

### 基础使用 - ScrcpyClient

```python
from src.executor.mobile_control import ScrcpyClient

# 创建客户端
client = ScrcpyClient()

# 连接设备
if client.connect():
    # 获取截图
    screenshot = client.get_screenshot()
    
    # 点击屏幕
    client.tap(500, 500)
    
    # 滑动
    client.swipe(500, 1000, 500, 500)
    
    # 输入文本
    client.input_text("Hello")
    
    # 断开连接
    client.disconnect()
```

### 高级使用 - DeviceController

```python
from src.executor.mobile_control import DeviceController

controller = DeviceController()

if controller.connect():
    # 获取截图（PIL Image 格式）
    screenshot = controller.get_screenshot()
    screenshot.save("screen.png")
    
    # 按百分比点击
    controller.tap_by_percent(0.5, 0.5)  # 屏幕中心
    
    # 按百分比滑动
    controller.swipe_by_percent(0.5, 0.7, 0.5, 0.3)  # 上滑
    
    # 输入文本
    controller.input_text("搜索内容")
    
    # 按下返回键
    controller.press_back()
```

## 测试连接

```bash
python src/executor/mobile_control/test_connection.py
```
