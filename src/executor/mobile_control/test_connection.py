#!/usr/bin/env python3
"""
测试脚本 - 验证 Android 设备连接和基础功能
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from src.executor.mobile_control.scrcpy_client import ScrcpyClient
from src.executor.mobile_control.device_controller import DeviceController, TradingController


def test_scrcpy_client():
    """测试基础 ScrcpyClient 功能"""
    print("=" * 60)
    print("测试 1: ScrcpyClient 基础功能")
    print("=" * 60)
    
    client = ScrcpyClient()
    
    try:
        # 1. 连接设备
        print("\n[1/4] 连接设备...")
        if not client.connect(max_size=1280, max_fps=30):
            print("❌ 连接失败")
            return False
        print("✅ 连接成功")
        
        # 2. 获取截图
        print("\n[2/4] 获取截图...")
        screenshot = client.get_screenshot()
        if screenshot:
            # screenshot 是 PIL Image 对象
            screenshot.save("test_screenshot.png")
            print(f"✅ 截图成功，已保存到 test_screenshot.png")
            print(f"   图片尺寸：{screenshot.size}")
        else:
            print("❌ 截图失败")
        
        # 3. 测试点击（屏幕中心）
        print("\n[3/4] 测试点击（屏幕中心）...")
        # 先获取设备尺寸
        size_output = client.device.shell("wm size")
        if "Physical size:" in size_output:
            size_str = size_output.split(":")[1].strip()
            width, height = map(int, size_str.split("x"))
            center_x, center_y = width // 2, height // 2
            print(f"   设备尺寸：{width}x{height}")
            print(f"   点击位置：({center_x}, {center_y})")
            client.tap(center_x, center_y)
            print("✅ 点击完成")
        else:
            print("⚠️  无法获取设备尺寸，跳过点击测试")
        
        # 4. 测试滑动
        print("\n[4/4] 测试滑动（从下到上）...")
        if "Physical size:" in size_output:
            width, height = width, height
            # 从底部 80% 位置滑动到顶部 30% 位置
            x = width // 2
            y1 = int(height * 0.8)
            y2 = int(height * 0.3)
            print(f"   滑动路径：({x}, {y1}) -> ({x}, {y2})")
            client.swipe(x, y1, x, y2, duration=200)
            print("✅ 滑动完成")
        
        # 断开连接
        print("\n断开连接...")
        client.disconnect()
        print("✅ 测试完成")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        client.disconnect()
        return False


def test_device_controller():
    """测试 DeviceController 高级功能"""
    print("\n" + "=" * 60)
    print("测试 2: DeviceController 高级功能")
    print("=" * 60)
    
    controller = DeviceController()
    
    try:
        # 1. 连接
        print("\n[1/5] 连接设备...")
        if not controller.connect():
            print("❌ 连接失败")
            return False
        print("✅ 连接成功")
        print(f"   设备尺寸：{controller.device_size[0]}x{controller.device_size[1]}")
        
        # 2. 获取截图（PIL 格式）
        print("\n[2/5] 获取 PIL 格式截图...")
        screenshot = controller.get_screenshot()
        if screenshot:
            screenshot.save("test_pil_screenshot.png")
            print(f"✅ 截图成功，已保存到 test_pil_screenshot.png")
            print(f"   图片尺寸：{screenshot.size}")
        else:
            print("❌ 截图失败")
        
        # 3. 百分比点击
        print("\n[3/5] 测试百分比点击（屏幕中心 50%, 50%）...")
        controller.tap_by_percent(0.5, 0.5)
        print("✅ 点击完成")
        
        # 4. 百分比滑动
        print("\n[4/5] 测试百分比滑动（上滑）...")
        controller.swipe_by_percent(0.5, 0.7, 0.5, 0.3, duration=300)
        print("✅ 滑动完成")
        
        # 5. 系统按键
        print("\n[5/5] 测试系统按键（返回键）...")
        controller.back()
        print("✅ 返回键已发送")
        
        controller.disconnect()
        print("\n✅ 所有测试完成")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        controller.disconnect()
        return False


def test_trading_controller():
    """测试 TradingController 交易场景功能"""
    print("\n" + "=" * 60)
    print("测试 3: TradingController 交易场景")
    print("=" * 60)
    
    # 可以替换为你的交易 APP 包名
    # 常见交易 APP 包名示例：
    # - 同花顺：com.hexin.plat.android
    # - 东方财富：com.eg.android.AlipayGphone (示例)
    # - 华泰证券：com.htsc.android.mobiletrade
    app_package = ""  # 留空则只测试基础功能
    
    controller = TradingController(app_package=app_package)
    
    try:
        # 1. 连接
        print("\n[1/4] 连接设备...")
        if not controller.connect():
            print("❌ 连接失败")
            return False
        print("✅ 连接成功")
        
        # 2. 启动 APP（如果指定了包名）
        if app_package:
            print(f"\n[2/4] 启动交易 APP: {app_package}")
            controller.launch_app()
            print("✅ APP 已启动")
        else:
            print("\n[2/4] 跳过 APP 启动（未指定包名）")
        
        # 3. 刷新操作
        print("\n[3/4] 测试下拉刷新...")
        controller.refresh()
        print("✅ 刷新完成")
        
        # 4. 获取截图
        print("\n[4/4] 获取当前界面截图...")
        screenshot = controller.get_screenshot()
        if screenshot:
            screenshot.save("test_trading界面.png")
            print("✅ 截图已保存到 test_trading 界面.png")
        else:
            print("❌ 截图失败")
        
        controller.disconnect()
        print("\n✅ 测试完成")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败：{e}")
        import traceback
        traceback.print_exc()
        controller.disconnect()
        return False


def check_adb_connection():
    """检查 ADB 连接状态"""
    print("=" * 60)
    print("前置检查：ADB 连接状态")
    print("=" * 60)
    
    try:
        from adbutils import adb
        
        # 列出设备
        devices = adb.device_list()
        print(f"\n找到的设备数量：{len(devices)}")
        
        if not devices:
            print("\n❌ 未找到任何 Android 设备")
            print("\n请检查:")
            print("  1. 设备是否已通过 USB 连接")
            print("  2. 是否已开启 USB 调试模式")
            print("  3. 运行 'adb devices' 确认设备可见")
            return False
        
        for i, device in enumerate(devices, 1):
            print(f"\n设备 {i}:")
            print(f"  序列号：{device.serial}")
            
            # 获取屏幕尺寸
            try:
                size_output = device.shell("wm size")
                if "Physical size:" in size_output:
                    size = size_output.split(":")[1].strip()
                    print(f"  屏幕尺寸：{size}")
            except Exception as e:
                print(f"  获取尺寸失败：{e}")
            
            # 获取 Android 版本
            try:
                version_output = device.shell("getprop ro.build.version.release")
                print(f"  Android 版本：{version_output.strip()}")
            except Exception as e:
                print(f"  获取版本失败：{e}")
        
        return True
        
    except Exception as e:
        print(f"\n❌ ADB 检查失败：{e}")
        return False


def main():
    """主测试函数"""
    print("\n" + "🚀" * 30)
    print("Android 设备控制模块 - 测试套件")
    print("🚀" * 30 + "\n")
    
    # 1. 检查 ADB 连接
    if not check_adb_connection():
        print("\n请先解决 ADB 连接问题")
        return
    
    print("\n" + "-" * 60 + "\n")
    
    # 2. 测试基础功能
    if not test_scrcpy_client():
        print("\n基础功能测试失败，跳过后续测试")
        return
    
    print("\n" + "-" * 60 + "\n")
    
    # 3. 测试高级功能
    if not test_device_controller():
        print("\n高级功能测试失败，跳过后续测试")
        return
    
    print("\n" + "-" * 60 + "\n")
    
    # 4. 测试交易场景（可选）
    response = input("是否测试 TradingController？(y/n): ")
    if response.lower() == 'y':
        test_trading_controller()
    
    print("\n" + "=" * 60)
    print("✅ 所有测试已完成！")
    print("=" * 60)
    print("\n生成的测试文件:")
    print("  - test_screenshot.png")
    print("  - test_pil_screenshot.png")
    print("  - test_trading 界面.png (如果执行了测试 3)")
    print("\n提示：查看截图确认操作是否成功")


if __name__ == "__main__":
    main()
