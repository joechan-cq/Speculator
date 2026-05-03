# 项目计划

## 已完成任务
- ✅ 检查并修复 src 目录下过时的代码注释
- ✅ 清理 executor 模块，删除 TradingAgent 和 TradingController 交易业务代码，保留 DeviceController 设备控制能力
- ✅ 1.1 封装 AndroidControlTool（懒加载连接模式）
- ✅ 创建 LLM & Tool 调试页面（前端 + 后端 API）
- ✅ MCP (Model Context Protocol) 集成与工具调用
- ✅ 完善 market_data 模块（新增市场概览、指数数据、情绪指标等）
- ✅ 完善 agents/tools 工具（新增 10+ 个投资分析工具）

---

## Android 设备自动化交易功能

> 目标：让 Agent 能够控制连接的 Android 设备，通过操作交易 APP 实现自动化交易

### Phase 1：基础能力封装

- [x] **1.1 封装 AndroidControlTool**
  - 继承 BaseTool 基类
  - 整合 DeviceController 的设备控制能力
  - 实现工具方法：observe(), tap(), input_text(), swipe(), press_key(), wait()
  - 添加设备连接状态管理

- [ ] **1.2 注册到 AI Agent**
  - AndroidControlTool 暂不注册到 AIStockAnalystAgent
  - 待交易执行 Agent 创建后，注册到交易 Agent
  - AIStockAnalystAgent 专注于股票分析，不包含设备控制能力

### Phase 2：交易流程自动化

- [ ] **2.1 定义交易流程状态机**
  - 定义标准交易流程：打开APP → 登录 → 进入交易页 → 输入代码 → 确认价格数量 → 提交 → 验证
  - 每个状态定义预期页面特征和下一步操作
  - 支持流程中断和恢复

- [ ] **2.2 实现操作确认机制**
  - 关键操作前 Agent 复述操作内容
  - 操作后截图验证页面变化
  - 不符合预期时自动重试或报错

- [ ] **2.3 异常处理机制**
  - 处理弹窗（登录过期、网络错误、确认对话框）
  - 处理页面加载延迟
  - 操作失败重试策略

### Phase 3：安全与优化

- [ ] **3.1 安全边界**
  - 单笔交易金额限制
  - 每日交易次数限制
  - 关键操作人工审核开关
  - 操作日志完整记录

- [ ] **3.2 UI 模板库**
  - 建立常见交易 APP 的页面模板
  - 固定按钮位置缓存（买入、卖出、确认等）
  - 支持多分辨率适配

- [ ] **3.3 性能优化**
  - 截图压缩和缓存
  - VLM 调用优化（减少不必要的分析）
  - 操作响应速度优化

### Phase 4：集成与测试

- [ ] **4.1 端到端测试**
  - 模拟完整交易流程
  - 测试异常场景处理
  - 验证安全性和准确性

- [ ] **4.2 与现有系统集成**
  - 与股票分析 Agent 联动
  - 根据分析结果自动触发交易
  - 交易结果反馈到分析系统

---

## 待讨论事项

- [x] 交易策略与执行如何解耦？ → 已解决：采用分层混合架构

---

## 自动化交易 Agent 系统（新增）

> 目标：构建每 30 分钟自动检查持仓并做出交易决策的智能 Agent 系统

### Phase 1：架构设计与文档

- [x] **1.1 创建架构设计文档**
  - ✅ 创建 `src/agents/trading_agent/ARCHITECTURE.md`
  - ✅ 详细的四层架构设计
  - ✅ 工作流程和数据流说明
  - ✅ 支持的策略和数据评估

- [x] **1.2 创建使用说明文档**
  - ✅ 创建 `src/agents/trading_agent/README.md`
  - ✅ 快速导航和实施计划

- [x] **1.3 创建 Markdown Rules 模板**
  - ✅ `src/agents/trading_agent/skills/rules/trading_discipline.md` - 交易纪律
  - ✅ `src/agents/trading_agent/skills/rules/risk_principles.md` - 风控原则
  - ✅ `src/agents/trading_agent/skills/rules/output_format.md` - 输出格式规范

### Phase 2: 基础框架实现

- [ ] **2.1 创建目录结构**
  - [ ] `src/agents/trading_agent/decision_agent/`
  - [ ] `src/agents/trading_agent/execution_agent/`
  - [ ] `src/agents/trading_agent/skills/`
  - [ ] `src/agents/trading_agent/validator/`

- [ ] **2.2 实现 BaseSkill 基类**
  - [ ] 继承 BaseTool
  - [ ] 支持从 YAML 加载配置
  - [ ] 支持启用/禁用控制

- [ ] **2.3 实现 RiskValidator**
  - [ ] 止损校验（亏损>5% 必须卖出）
  - [ ] 仓位校验（单股>30% 禁止买入）
  - [ ] 现金校验（现金<10% 禁止买入）
  - [ ] 频率校验（单日>2 次 拒绝交易）

### Phase 3: 策略 Skills 实现

- [ ] **3.1 趋势跟踪策略**
  - [ ] 实现 `TrendFollowingSkill`
  - [ ] 计算 MA5、MA20
  - [ ] 判断趋势方向
  - [ ] 生成买卖信号

- [ ] **3.2 均值回归策略**
  - [ ] 实现 `MeanReversionSkill`
  - [ ] 计算布林带
  - [ ] 获取 PE 历史分位
  - [ ] 判断回归机会

- [ ] **3.3 动量策略**
  - [ ] 实现 `MomentumSkill`
  - [ ] 计算价格动量
  - [ ] 获取资金流向
  - [ ] 生成动量信号

### Phase 4: Decision Agent 实现

- [ ] **4.1 实现 TradingDecisionAgent**
  - [ ] 注入 Markdown Rules
  - [ ] 集成策略 Skills
  - [ ] 集成 Risk Validator
  - [ ] LLM 综合决策

- [ ] **4.2 单元测试**
  - [ ] 测试各策略 Skills
  - [ ] 测试 Risk Validator
  - [ ] 测试 Decision Agent

### Phase 5: Execution Agent 实现

- [ ] **5.1 实现 TradingExecutionAgent**
  - [ ] 只负责执行，不做决策
  - [ ] 集成 AndroidControlTool
  - [ ] 实现交易流程

- [ ] **5.2 端到端测试**
  - [ ] 模拟完整交易流程
  - [ ] 测试异常处理
  - [ ] 验证安全性

### Phase 6: 调度器与集成

- [ ] **6.1 实现 30 分钟定时触发**
  - [ ] 创建定时任务调度器
  - [ ] 交易日判断
  - [ ] 交易时间判断

- [ ] **6.2 日志与监控**
  - [ ] 记录所有决策
  - [ ] 记录所有交易
  - [ ] 异常告警

- [ ] **6.3 系统集成**
  - [ ] 与现有 MarketData 集成
  - [ ] 与现有 Collector 集成
  - [ ] 与前端集成