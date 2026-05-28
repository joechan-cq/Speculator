# 自动化交易 Agent 架构设计

## 一、核心理念

**单次对话，完整流程**

- 一次 `run_async()` 调用，LLM 有完整记忆
- 代码只负责：风控校验 + 数据库操作 + 系统反馈注入
- LLM 负责：感知 → 决策 → 执行 → 记录

---

## 二、初始化阶段

```
1. 读取历史决策记录（从数据库）
2. 构建初始 prompt = 系统提示词（prompt.md） + 历史决策上下文
3. 开始对话
```

**初始 prompt 示例：**
```
你是专业的交易 Agent，具备以下能力：
1. 股票分析（行情、财务、新闻、估值等）
2. Android 设备控制（截图、点击、输入、滑动）
3. 交易决策（BUY/SELL/CANCEL/HOLD/DONE）
4. 数据库操作（通过 TradeHistoryTool 保存/更新记录）

工作流程：
1. 启动时获取当前持仓和订单状态
2. 制定交易策略（根据市场情况决定）
3. 生成决策（BUY/SELL/WAKEUP）
4. 等待系统风控校验
5. 风控通过后，通过 AndroidControlTool 执行交易
6. 通过 TradeHistoryTool 保存结果到数据库
7. 或者决定暂停操作，设置下次唤醒时间

历史决策：
- 20260525_1: BUY 600519 100股 (状态：executed)
- 20260525_2: SELL 600519 50股 (状态：executed)
- ...

请开始你的工作。
```

---

## 三、对话循环

```
┌─────────────────────────────────────────────────────────────┐
│ 对话循环（LLM 有完整记忆）                                    │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  LLM 推理                                                    │
│    ↓                                                         │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ LLM 输出类型判断                                      │   │
│  ├──────────────────────────────────────────────────────┤   │
│  │                                                       │   │
│  │ ① 工具调用（行情/Android 控制等）                     │   │
│  │    → 正常执行工具                                     │   │
│  │    → 工具结果自动注入对话                             │   │
│  │    → 继续循环                                         │   │
│  │                                                       │   │
│  │ ② 决策输出（BUY/SELL）                                │   │
│  │    → 代码拦截 JSON                                    │   │
│  │    → 执行风控校验                                     │   │
│  │    → 将风控结果作为"用户消息"注入对话                  │   │
│  │    → 继续循环                                         │   │
│  │                                                       │   │
│  │ ③ 决策输出（CANCEL）                                  │   │
│  │    → 直接允许（不执行风控）                           │   │
│  │    → 将允许结果作为"用户消息"注入对话                  │   │
│  │    → 继续循环                                         │   │
│  │                                                       │   │
│  │ ④ 终止决策（DONE）                                    │   │
│  │    → 退出循环                                         │   │
│  │                                                       │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

**重要约束：**
- CANCEL 撤单操作不计入交易次数限制
- 如果需要执行多个交易，请分多次对话进行

---

## 四、系统反馈注入机制

**当 LLM 输出决策后，代码拦截并注入反馈：**

```
LLM 输出：{"action": "BUY", "stock_code": "600519", "volume": 100, ...}
          ↓
代码执行风控校验
          ↓
代码注入消息到对话：

【风控通过】
{
  role: "user",
  content: "系统反馈：\n- 决策类型：BUY\n- 风控结果：通过\n- decision_id：600519.SH_20260525093000_1\n- 请通过 AndroidControlTool 执行交易，然后使用 TradeHistoryTool 保存结果"
}

【风控拒绝】
{
  role: "user",
  content: "系统反馈：\n- 决策类型：BUY\n- 风控结果：拒绝\n- 拒绝原因：单股仓位超过 30%\n- 建议：减少买入数量至 50 股以内"
}
          ↓
LLM 看到反馈，继续对话（有完整上下文）
```

---

## 五、TradeHistoryTool 设计

**LLM 可调用的数据库操作工具：**

```
TradeHistoryTool
├── insert_decision(decision_id, stock_code, action, volume, price, order_status)
│   → 插入决策记录到数据库
│   → 返回：{"success": true, "decision_id": "xxx"}
│
├── update_order(decision_id, order_status, executed_volume, executed_price, cancel_reason)
│   → 更新订单状态
│   → 返回：{"success": true, "message": "订单状态已更新"}
│
└── query_history(stock_code, limit)
    → 查询历史决策
    → 返回：历史决策列表
```

**LLM 使用示例：**
```
LLM: (通过 AndroidControlTool 执行交易)
LLM: (截图确认订单已提交)
LLM: 调用 TradeHistoryTool.insert_decision(
       decision_id="600519.SH_20260525093000_1",
       stock_code="600519",
       action="BUY",
       volume=100,
       price=1800.00,
       order_status="submitted"
     )
系统：{"success": true, "decision_id": "600519.SH_20260525093000_1"}
LLM: {"action": "DONE", "reason": "已完成建仓"}
```

---

## 六、风控校验流程

```
LLM 输出 BUY/SELL 决策
          ↓
代码解析 JSON
          ↓
代码执行风控校验（RiskValidator）
          ↓
┌─────────────────────────────────────────┐
│ 风控通过：                               │
│ - 生成 decision_id                       │
│ - 注入反馈到对话                         │
│                                          │
│ 风控拒绝：                               │
│ - 注入反馈到对话（包含拒绝原因和建议）    │
└─────────────────────────────────────────┘
          ↓
LLM 看到反馈，决定下一步
```

**注意：**
- 代码**不主动保存**任何决策记录
- 所有记录由 LLM 在交易完成后通过 TradeHistoryTool 保存
- 代码只负责风控拦截和工具执行

---

## 七、终止条件

1. **LLM 输出 DONE** - 正常终止
2. **达到最大迭代次数** - 防止无限循环（建议 50 次）
3. **连续 N 次工具调用失败** - 异常终止

---

## 八、文件结构

```
trading_agent/
├── trading_agent.py          # 重写：自定义 execute，保持对话记忆
├── prompt.md                 # 更新：说明单次对话完整流程
├── risk_validator.py         # 保持不变
├── trade_history_tool.py     # 新增：LLM 可调用的数据库操作工具
└── database/                 # 保持不变
    ├── db_manager.py
    ├── history_query.py
    └── models.py
```

---

## 九、关键代码逻辑（伪代码）

```python
class TradingAgent(BaseAnalystAgent):
    
    async def analyze_and_trade(self, **kwargs):
        """入口方法"""
        # 1. 读取历史
        history = db.get_recent_decisions(limit=30)
        
        # 2. 构建初始 prompt
        initial_prompt = self._build_initial_prompt(history)
        
        # 3. 调用自定义 execute（保持对话记忆）
        result = await self._execute_trading_loop(initial_prompt)
        
        return result
    
    async def _execute_trading_loop(self, initial_prompt):
        """自定义执行循环"""
        # 初始化对话（只初始化一次）
        self._messages = [
            AgentMessage(role="system", content=self.system_prompt),
            AgentMessage(role="user", content=initial_prompt)
        ]
        
        max_iterations = 50
        iteration = 0
        
        while iteration < max_iterations:
            iteration += 1
            
            # LLM 推理（可能调用工具）
            response = await self._call_llm()
            
            # 处理响应
            if response.tool_calls:
                # 正常执行工具（行情、Android 控制、TradeHistoryTool）
                await self._execute_tools(response.tool_calls)
                continue
            
            if response.content:
                # 尝试解析决策
                parsed = parse_llm_output(response.content)
                
                if parsed['action'] == 'DONE':
                    break
                
                elif parsed['action'] in ['BUY', 'SELL']:
                    # 执行风控
                    risk_result = self._validate_risk(parsed)
                    
                    # 注入系统反馈到对话
                    self._messages.append(
                        AgentMessage(role="user", content=risk_result)
                    )
                    continue
                
                elif parsed['action'] == 'CANCEL':
                    # 直接允许
                    self._messages.append(
                        AgentMessage(role="user", content="系统反馈：CANCEL 决策已允许，请执行撤单操作")
                    )
                    continue
                
                elif parsed['action'] in ['INSERT', 'UPDATE']:
                    # 执行数据库操作
                    db_result = self._handle_db_operation(parsed)
                    
                    # 注入数据库操作结果
                    self._messages.append(
                        AgentMessage(role="user", content=db_result)
                    )
                    continue
        
        return self._build_final_result()
```

---

## 十、与现有架构的对比

| 维度 | 旧架构 | 新架构 |
|------|--------|--------|
| 对话次数 | 多次（每轮全新对话） | 单次（保持完整记忆） |
| LLM 记忆 | 无（每轮失忆） | 有（完整上下文） |
| 风控反馈 | 通过 context 传递（易丢失） | 通过对话消息注入（可靠） |
| decision_id 传递 | 断裂 | 连贯（在对话中） |
| 数据库操作 | 代码代劳 | LLM 调用 TradeHistoryTool |
| 流程控制 | 代码外部循环 | 代码拦截 + 对话继续 |
| 初始化 | 需要指定任务 | 只需要历史决策 |
| 决策记录 | 代码主动保存 | LLM 交易后保存 |
