---
name: "output_format"
description: "输出格式规范 - 定义决策结果的标准 JSON 格式"
tags: [output, format, json]
priority: "HIGH"
---

# 输出格式规范

## 决策结果格式

所有决策必须使用 JSON 格式输出，包含以下字段：

```json
{
  "action": "BUY|SELL|HOLD",
  "stock_code": "600519",
  "stock_name": "贵州茅台",
  "reason": "详细说明决策理由，包括趋势判断、资金流向、估值水平等",
  "confidence": 0.75,
  "target_price": 1850.0,
  "volume": 100,
  "stop_loss": 1800.0,
  "take_profit": 1900.0
}
```

## 字段说明

### action (必填)

**类型**: 字符串  
**取值**: "BUY" | "SELL" | "HOLD"  
**说明**: 决策动作

| 值 | 含义 | 适用场景 |
|----|------|---------|
| BUY | 买入 | 趋势向上 + 资金流入 + 估值合理 |
| SELL | 卖出 | 触发止损/止盈 或 趋势转弱 |
| HOLD | 观望 | 方向不明 或 无明确机会 |

---

### stock_code (必填)

**类型**: 字符串  
**示例**: "600519"  
**说明**: 股票代码（6 位数字）

---

### stock_name (必填)

**类型**: 字符串  
**示例**: "贵州茅台"  
**说明**: 股票名称

---

### reason (必填)

**类型**: 字符串  
**最小长度**: 20 个字符  
**说明**: 详细的决策理由

**好的理由示例**:
```
"多头趋势：价格 1850 > MA5(1830) > MA20(1800)，主力资金连续 3 日净流入，
估值合理（PE 分位 35%），置信度较高"
```

**差的理由示例**:
```
"感觉会涨"  ❌ 太模糊
"看好"      ❌ 没有依据
"技术面好"  ❌ 不具体
```

**理由必须包含**:
- 趋势判断（多头/空头/震荡）
- 关键数据支持（价格、均线、资金等）
- 估值水平（如有）

---

### confidence (必填)

**类型**: 浮点数  
**范围**: 0.5 - 0.9  
**说明**: 决策置信度

| 值 | 含义 |
|----|------|
| 0.9 | 极高把握（止损、多策略共振） |
| 0.75 | 高把握（趋势明确 + 资金配合） |
| 0.65 | 中等把握（单一策略信号） |
| 0.5 | 低把握（震荡市） |

**注意**: 
- 不能超过 0.9（保持谦逊）
- 不能低于 0.5（否则应该 HOLD）

---

### target_price (必填)

**类型**: 浮点数  
**说明**: 目标价格（买入价或卖出价）  
**要求**: 必须是合理的市场价格

---

### volume (BUY/SELL 时必填)

**类型**: 整数  
**说明**: 交易数量（股数）  
**要求**: 
- 必须是 100 的整数倍（A 股 1 手=100 股）
- 不能超过可用资金/持仓

---

### stop_loss (必填)

**类型**: 浮点数  
**说明**: 止损价格  
**要求**: 
- 必须低于当前价格（对于买入）
- 通常是关键支撑位
- 亏损幅度不超过 5%

**计算示例**:
```
当前价：1850
止损价：1800  (亏损约 2.7%)
```

---

### take_profit (必填)

**类型**: 浮点数  
**说明**: 止盈价格  
**要求**: 
- 必须高于当前价格（对于买入）
- 通常是关键压力位
- 风险收益比至少 1:2

**计算示例**:
```
当前价：1850
止盈价：1900  (盈利约 2.7%)
止损价：1800  (亏损约 2.7%)
风险收益比：1:1 (建议至少 1:2)
```

---

## 完整示例

### 示例 1：买入决策

```json
{
  "action": "BUY",
  "stock_code": "600519",
  "stock_name": "贵州茅台",
  "reason": "多头趋势：价格 1850 > MA5(1830) > MA20(1800)，主力资金连续 3 日净流入 5 亿元，北向资金增持，估值合理（PE 分位 35%），趋势跟踪和动量策略共振",
  "confidence": 0.75,
  "target_price": 1850.0,
  "volume": 100,
  "stop_loss": 1800.0,
  "take_profit": 1900.0
}
```

### 示例 2：卖出决策（止损）

```json
{
  "action": "SELL",
  "stock_code": "600519",
  "stock_name": "贵州茅台",
  "reason": "触发止损规则：当前价 1700，成本价 1800，亏损 5.5%，根据风控铁律必须立即止损",
  "confidence": 0.9,
  "target_price": 1700.0,
  "volume": 100,
  "stop_loss": null,
  "take_profit": null
}
```

### 示例 3：持有观望

```json
{
  "action": "HOLD",
  "stock_code": "600519",
  "stock_name": "贵州茅台",
  "reason": "震荡市：MA5(1825) 与 MA20(1820) 纠缠，方向不明，成交量萎缩，建议继续观望等待明确信号",
  "confidence": 0.5,
  "target_price": null,
  "volume": 0,
  "stop_loss": 1780.0,
  "take_profit": 1880.0
}
```

---

## 格式校验规则

```python
def validate_decision(decision: Dict) -> ValidationResult:
    # 检查必填字段
    required_fields = ["action", "stock_code", "stock_name", "reason", "confidence"]
    for field in required_fields:
        if field not in decision:
            return ValidationResult(False, f"缺少必填字段：{field}")
    
    # 检查 action 取值
    if decision["action"] not in ["BUY", "SELL", "HOLD"]:
        return ValidationResult(False, "action 必须是 BUY/SELL/HOLD")
    
    # 检查 confidence 范围
    if not (0.5 <= decision["confidence"] <= 0.9):
        return ValidationResult(False, "confidence 必须在 0.5-0.9 之间")
    
    # 检查 reason 长度
    if len(decision["reason"]) < 20:
        return ValidationResult(False, "reason 太短，必须详细说明理由")
    
    # 检查 volume（如果是 BUY/SELL）
    if decision["action"] in ["BUY", "SELL"]:
        if decision.get("volume", 0) % 100 != 0:
            return ValidationResult(False, "volume 必须是 100 的整数倍")
    
    return ValidationResult(True)
```

---

## 常见错误

### ❌ 错误 1：字段缺失

```json
{
  "action": "BUY",
  "stock_code": "600519"
  // 缺少 stock_name, reason, confidence 等
}
```

### ❌ 错误 2：confidence 超出范围

```json
{
  "confidence": 0.95  // ❌ 不能超过 0.9
}
```

### ❌ 错误 3：reason 太模糊

```json
{
  "reason": "感觉会涨"  // ❌ 必须基于数据和逻辑
}
```

### ❌ 错误 4：volume 不是 100 的倍数

```json
{
  "volume": 150  // ❌ 必须是 100 的整数倍
}
```

---

## 最佳实践

1. ✅ **理由要具体**：基于数据、指标、逻辑
2. ✅ **置信度要合理**：不要过度自信
3. ✅ **止损必须设置**：保护本金
4. ✅ **风险收益比至少 1:2**：盈亏比要合理
5. ✅ **JSON 格式要规范**：便于程序解析

---

## 注意事项

- 所有字段名必须使用英文
- 字符串必须用双引号
- 数字不需要引号
- null 表示不适用
- 保持 JSON 格式整洁（便于阅读）
