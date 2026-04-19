"""
交易 Agent 示例
展示如何使用 DeviceController 和 TradingController 进行交易操作
"""

from .mobile_control.device_controller import DeviceController, TradingController
from .mobile_control.scrcpy_client import ScrcpyClient


class TradingAgent:
    """
    交易 Agent
    负责执行具体的交易操作
    """
    
    def __init__(self, device_serial: str = None, app_package: str = ""):
        """
        初始化交易 Agent
        
        Args:
            device_serial: 设备序列号
            app_package: 交易 APP 包名
        """
        self.controller = TradingController(device_serial, app_package)
        self.connected = False
        
    def connect(self) -> bool:
        """连接设备"""
        self.connected = self.controller.connect()
        return self.connected
    
    def execute_buy(self, stock_code: str, price: float, quantity: int) -> bool:
        """
        执行买入操作
        
        Args:
            stock_code: 股票代码
            price: 买入价格
            quantity: 买入数量
            
        Returns:
            操作是否成功
        """
        if not self.connected:
            print("设备未连接")
            return False
        
        try:
            # TODO: 实现具体的买入流程
            # 1. 导航到交易页面
            # 2. 输入股票代码
            # 3. 输入价格和数量
            # 4. 确认买入
            
            print(f"执行买入：{stock_code} @ {price} x {quantity}")
            return True
            
        except Exception as e:
            print(f"买入操作失败：{e}")
            return False
    
    def execute_sell(self, stock_code: str, price: float, quantity: int) -> bool:
        """
        执行卖出操作
        
        Args:
            stock_code: 股票代码
            price: 卖出价格
            quantity: 卖出数量
            
        Returns:
            操作是否成功
        """
        if not self.connected:
            print("设备未连接")
            return False
        
        try:
            # TODO: 实现具体的卖出流程
            print(f"执行卖出：{stock_code} @ {price} x {quantity}")
            return True
            
        except Exception as e:
            print(f"卖出操作失败：{e}")
            return False
    
    def get_current_price(self, stock_code: str) -> float:
        """
        获取股票当前价格
        
        Args:
            stock_code: 股票代码
            
        Returns:
            当前价格
        """
        if not self.connected:
            return 0.0
        
        # TODO: 通过 OCR 或其他方式获取价格
        return self.controller.get_stock_price(stock_code)
    
    def refresh_market(self):
        """刷新行情"""
        self.controller.refresh()
    
    def disconnect(self):
        """断开连接"""
        self.controller.disconnect()
        self.connected = False


if __name__ == "__main__":
    # 使用示例
    agent = TradingAgent(app_package="com.example.trading")
    
    if agent.connect():
        print("交易 Agent 已就绪")
        
        # 刷新行情
        agent.refresh_market()
        
        # 执行交易
        # agent.execute_buy("000001", 10.5, 100)
        
        agent.disconnect()
