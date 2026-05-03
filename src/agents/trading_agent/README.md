# 自动化交易 Agent

> 基于分层混合架构的智能交易系统

---

## 📋 快速导航

- [架构设计](ARCHITECTURE.md) - 详细的架构设计文档
- [实施计划](#-实施计划) - 分阶段实施路线图

---

## 🎯 项目目标

构建一个**每 30 分钟自动检查持仓并做出交易决策**的智能 Agent 系统，具备：

- ✅ **趋势跟踪** - 识别市场趋势，顺势而为
- ✅ **均值回归** - 低买高卖，回归价值
- ✅ **动量策略** - 跟踪资金，强者恒强
- ✅ **严格风控** - 硬编码规则，100% 执行
- ✅ **自动执行** - Android 设备控制，无人值守

---

## 🏗️ 架构概览

```
┌─────────────────────────────────────────────────────────────┐
│              四层架构                                        │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Layer 1: Markdown Rules (行为准则)                         │
│  ├─ 交易纪律                                                 │
│  ├─ 风控原则                                                 │
│  └─ 输出格式                                                 │
│                                                             │
│  Layer 2: Decision Agent (决策大脑)                         │
│  ├─ 调用策略 Skills                                          │
│  ├─ 综合判断                                                 │
│  └─ 输出决策                                                 │
│                                                             │
│  Layer 3: Risk Validator (外部校验)                         │
│  ├─ 止损校验（亏损>5% 必须卖出）                             │
│  ├─ 仓位校验（单股>30% 禁止买入）                            │
│  └─ 频率校验（单日>2 次 拒绝交易）                           │
│                                                             │
│  Layer 4: Execution Agent (执行者)                          │
│  ├─ 接收订单                                                 │
│  ├─ 控制 Android 设备                                        │
│  └─ 执行交易                                                 │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 📁 目录结构

```
trading_agent/
├── ARCHITECTURE.md          # 架构设计文档
├── README.md                # 本文件
│
├── decision_agent/
│   ├── ai_agent.py          # Decision Agent 实现
│   └── prompts.py           # Prompt 模板
│
├── execution_agent/
│   └── ai_agent.py          # Execution Agent 实现
│
├── skills/
│   ├── base_skill.py        # Skill 基类
│   │
│   ├── rules/
│   │   ├── trading_discipline.md    # 交易纪律
│   │   ├── risk_principles.md       # 风控原则
│   │   └── output_format.md         # 输出格式规范
│   │
│   ├── strategies/
│   │   ├── trend_following.py       # 趋势跟踪
│   │   ├── mean_reversion.py        # 均值回归
│   │   └── momentum.py              # 动量策略
│   │
│   └── risk_control/
│       ├── position_limit.py        # 仓位控制
│       └── stop_loss.py             # 止损管理
│
└── validator/
    └── risk_validator.py    # 风险校验器
```

---

## 🚀 核心特性

### 1. 分层混合架构

- **Markdown Rules**: 人类可读的行为准则
- **Python Skills**: 精确计算的业务逻辑
- **硬编码校验**: 100% 可靠的风控规则
- **LLM 决策**: 发挥推理优势

### 2. 多策略融合

```python
Decision Agent
  ├─ 趋势跟踪 (40% 权重)
  ├─ 均值回归 (30% 权重)
  ├─ 动量策略 (30% 权重)
  └─ LLM 综合判断
```

### 3. 严格风控

- ✅ 止损铁律：亏损>5% 必须卖出
- ✅ 仓位限制：单股>30% 禁止买入
- ✅ 现金要求：现金<10% 禁止买入
- ✅ 频率控制：单日>2 次 拒绝交易

### 4. 决策执行分离

- **Decision Agent**: 只负责决策，不做执行
- **Execution Agent**: 只负责执行，不做决策
- **可替换**: 执行方式可切换（Android/API）

---

## 📊 支持的数据

### 行情数据

- ✅ K 线数据（日线/周线/月线/30 分钟）
- ✅ 实时价格
- ✅ 成交量、成交额
- ✅ 涨跌幅

### 资金流向

- ✅ 主力资金流向
- ✅ 北向资金流向
- ✅ 龙虎榜数据
- ✅ 行业资金流向

### 财务数据

- ✅ PE、PB、ROE
- ✅ PE 历史分位
- ✅ 营收、净利润

### 市场情绪

- ✅ 涨跌家数
- ✅ 涨停/跌停家数
- ✅ 市场情绪指标

---

## 🎯 支持的策略

### 1. 趋势跟踪策略

**逻辑**:
```
价格 > MA5 > MA20 → 多头趋势 → BUY
价格 < MA5 < MA20 → 空头趋势 → SELL
均线纠缠 → 震荡市 → HOLD
```

**数据需求**:
- ✅ K 线数据
- ✅ 均线计算

---

### 2. 均值回归策略

**逻辑**:
```
价格 < 布林带下轨 + PE 分位<20% → BUY
价格 > 布林带上轨 + PE 分位>80% → SELL
```

**数据需求**:
- ✅ 历史价格
- ✅ 估值指标

---

### 3. 动量策略

**逻辑**:
```
价格动量>5% + 主力资金流入 → BUY
价格动量<-5% + 主力资金流出 → SELL
```

**数据需求**:
- ✅ 价格变化
- ✅ 资金流向

---

## 🔄 工作流程

### 30 分钟决策周期

```
09:30 → 准备上下文（持仓、市场数据）
  │
  ▼
09:31 → Decision Agent 分析
        ├─ 调用趋势跟踪 Skill
        ├─ 调用均值回归 Skill
        ├─ 调用动量策略 Skill
        └─ LLM 综合决策
  │
  ▼
09:32 → Risk Validator 校验
        ├─ 检查止损规则
        ├─ 检查仓位限制
        └─ ✅ 通过 / ❌ 拒绝
  │
  ▼
09:33 → Execution Agent 执行
        ├─ 接收订单
        ├─ 控制 Android 设备
        └─ 执行交易
  │
  ▼
10:00 → 下次检查...
```

---

## 🛠️ 实施计划

### Phase 1: 基础框架（1-2 周）

- [ ] 创建目录结构
- [ ] 实现 BaseSkill 基类
- [ ] 实现 RiskValidator
- [ ] 创建 Markdown Rules 模板

**状态**: ⏳ 待开始

---

### Phase 2: 策略 Skills（2-3 周）

- [ ] 实现 TrendFollowingSkill（趋势跟踪）
- [ ] 实现 MeanReversionSkill（均值回归）
- [ ] 实现 MomentumSkill（动量策略）
- [ ] 单元测试

**状态**: ⏳ 待开始

---

### Phase 3: Decision Agent（1-2 周）

- [ ] 实现 TradingDecisionAgent
- [ ] 集成 Skills
- [ ] 集成 Markdown Rules
- [ ] 集成 Risk Validator
- [ ] 集成测试

**状态**: ⏳ 待开始

---

### Phase 4: Execution Agent（2-3 周）

- [ ] 实现 TradingExecutionAgent
- [ ] 集成 AndroidControlTool
- [ ] 端到端测试
- [ ] 安全性测试

**状态**: ⏳ 待开始

---

### Phase 5: 调度器（1 周）

- [ ] 实现 30 分钟定时触发
- [ ] 日志记录
- [ ] 监控告警
- [ ] 异常处理

**状态**: ⏳ 待开始

---

## 📝 配置示例

### Skill 配置

`config/skills/trend_following.yaml`

```yaml
name: "trend_following_strategy"
enabled: true
version: "1.0.0"

params:
  ma_short: 5
  ma_long: 20
  trend_threshold: 0.02
```

### Markdown Rules

`.trae/skills/trading_discipline.md`

```markdown
# 交易纪律

## 核心原则
1. 风险控制优先
2. 严格执行止损
3. 避免情绪化交易
4. 保持耐心等待

## 输出格式
必须用 JSON 格式输出决策结果
```

---

## 🧪 测试策略

### 单元测试

```python
def test_trend_following_skill():
    skill = TrendFollowingSkill()
    result = skill.analyze("600519", "30min")
    assert result["signal"] in ["buy", "sell", "hold"]

def test_risk_validator():
    validator = RiskValidator()
    # 测试止损规则
    result = validator.validate(decision, context)
    assert result.passed == False
```

### 端到端测试

```python
async def test_full_workflow():
    # 模拟完整决策流程
    agent = TradingDecisionAgent()
    decision = await agent.make_decision(context)
    
    # 校验
    validator = RiskValidator()
    validation = validator.validate(decision, context)
    
    # 执行
    executor = TradingExecutionAgent()
    result = await executor.execute_trade(decision)
```

---

## 📚 相关文档

- [架构设计](ARCHITECTURE.md) - 详细的架构设计
- [BaseTool](../base_tool.py) - Tool 基类
- [BaseAgent](../base_agent.py) - Agent 基类
- [MarketDataTool](../tools/market_data_tool.py) - 行情数据工具
- [AndroidControlTool](../tools/android_control_tool.py) - 设备控制工具

---

## ⚠️ 风险提示

1. **本系统仅供参考，不构成投资建议**
2. **股市有风险，投资需谨慎**
3. **建议先在模拟环境测试**
4. **实盘交易请设置小额限额**
5. **定期审查和更新策略**

---

## 📞 联系方式

如有疑问或建议，请联系项目维护者。

---

## 📄 许可证

遵循项目主许可证。
