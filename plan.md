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

## 自动化交易 Agent 系统

> 目标：构建每 30 分钟自动检查持仓并做出交易决策的智能 Agent 系统
>
> 核心设计：LLM 视觉识别 + 数据库持久化 + 动态调度

### Phase 0: 环境准备

- [ ] **0.1 依赖安装**
  - [ ] 安装 APScheduler（`pip install apscheduler`）
  - [ ] 安装相关依赖（pytz 等）

- [ ] **0.2 数据目录创建**
  - [ ] 创建 `data/` 目录
  - [ ] 配置目录权限

- [ ] **0.3 现有代码调研**
  - [ ] 调研现有 BaseTool、BaseAgent 实现
  - [ ] 调研现有 MarketData 模块
  - [ ] 调研现有 Android 控制能力

### Phase 1: 架构设计与文档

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
  - [ ] `src/agents/trading_agent/scheduler/`
  - [ ] `src/agents/trading_agent/database/`
  - [ ] `data/trading_logs.sqlite`

- [ ] **2.2 实现 BaseSkill 基类**
  - [ ] 继承 BaseTool
  - [ ] 支持从 YAML 加载配置
  - [ ] 支持启用/禁用控制

- [ ] **2.3 实现 RiskValidator**
  - [ ] 止损校验（亏损>5% 必须卖出）
  - [ ] 仓位校验（单股>30% 禁止买入）
  - [ ] 现金校验（现金<10% 禁止买入）
  - [ ] 频率校验（单日>2 次 拒绝交易）

### Phase 2.5: 数据库实现

- [x] **2.5.1 数据库模型定义**
  - [x] 创建 `src/agents/trading_agent/database/models.py`
  - [x] 定义 SQLAlchemy ORM 模型：
    - [x] `Decision` - 交易决策模型
    - [x] `RiskValidation` - 风控校验模型
    - [x] `PositionSnapshot` - 持仓快照模型
    - [x] `KeyEvent` - 关键事件模型
  - [x] 模型继承 `src/storage/base.py` 的 Base 类

- [x] **2.5.2 数据库操作封装**
  - [x] 创建 `src/agents/trading_agent/database/db_manager.py`
  - [x] 使用 `SQLAlchemyDatabase` 管理会话
  - [x] 实现决策相关操作：
    - [x] `insert_decision()` - 插入决策记录
    - [x] `update_decision_status()` - 更新执行状态
    - [x] `get_decision_by_id()` - 根据 ID 查询
  - [x] 实现风控校验操作：
    - [x] `insert_validation()` - 插入校验记录
    - [x] `get_validation_by_decision_id()` - 关联查询
  - [x] 实现持仓快照操作：
    - [x] `insert_snapshot()` - 插入快照记录
    - [x] `get_snapshots_by_date()` - 按日期查询

- [x] **2.5.3 历史记录查询**
  - [x] 实现 `get_recent_decisions(limit)` - 查询最近决策
  - [x] 实现 `get_today_summary()` - 查询今日统计
  - [x] 实现 `get_historical_stats()` - 查询历史表现
  - [x] 实现 `get_key_events(limit)` - 查询关键事件
  - [x] 实现 `load_history_for_llm()` - LLM 上下文加载

- [x] **2.5.4 数据库初始化与测试**
  - [x] 创建 `src/agents/trading_agent/database/init_db.py`
  - [x] 调用 `SQLAlchemyDatabase.init_tables()` 初始化表结构
  - [x] 测试 ORM 模型 CRUD 操作
  - [x] 测试查询性能
  - [x] 测试数据完整性（外键约束）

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

- [ ] **6.1 实现 APScheduler 调度器**
  - [ ] 创建 `scheduler/trading_scheduler.py`
  - [ ] 配置 SQLite JobStore 持久化
  - [ ] 实现动态间隔调整
  - [ ] 实现任务错过处理（misfire_grace_time）

- [ ] **6.2 实现系统服务配置**
  - [ ] macOS: 创建 launchd plist 配置
  - [ ] 实现开机自启
  - [ ] 实现崩溃重启
  - [ ] 配置日志管理

- [ ] **6.3 交易日和时间判断**
  - [ ] 判断是否为交易日
  - [ ] 判断是否在交易时间内（9:30-15:00）
  - [ ] 午间休市处理（11:30-13:00）
  - [ ] 节假日自动跳过

- [ ] **6.4 动态唤醒间隔**
  - [ ] LLM 建议下次唤醒间隔
  - [ ] 实现间隔调整逻辑
  - [ ] 限制最小/最大间隔（5分钟 - 2小时）
  - [ ] 记录间隔调整历史

- [ ] **6.5 日志与监控**
  - [ ] 记录所有决策
  - [ ] 记录所有交易
  - [ ] 记录调度器状态
  - [ ] 异常告警机制

- [ ] **6.6 系统集成**
  - [ ] 与现有 MarketData 集成
  - [ ] 与现有 Collector 集成
  - [ ] 与前端集成

---

### Phase 7: 测试与部署

- [ ] **7.1 单元测试**
  - [ ] 测试数据库 CRUD 操作
  - [ ] 测试 RiskValidator 校验逻辑
  - [ ] 测试各策略 Skills
  - [ ] 测试调度器功能

- [ ] **7.2 集成测试**
  - [ ] 测试 Decision Agent 完整流程
  - [ ] 测试 Execution Agent 执行流程
  - [ ] 测试端到端交易流程
  - [ ] 测试异常场景处理

- [ ] **7.3 模拟盘测试**
  - [ ] 使用历史数据回测
  - [ ] 使用实时数据模拟交易
  - [ ] 验证策略有效性
  - [ ] 验证风控规则

- [ ] **7.4 实盘测试（小额）**
  - [ ] 小额资金实盘测试
  - [ ] 验证 Android 控制准确性
  - [ ] 监控交易执行结果
  - [ ] 收集问题并优化

- [ ] **7.5 部署文档**
  - [ ] 编写部署指南
  - [ ] 编写配置说明
  - [ ] 编写故障排查手册
  - [ ] 编写运维监控文档

---

## 实施优先级建议

### 第一阶段（基础框架）
1. Phase 0: 环境准备（1 天）
2. Phase 1: 架构设计与文档（已完成）
3. Phase 2: 基础框架实现（2-3 天）
4. Phase 2.5: 数据库实现（2-3 天）

### 第二阶段（核心能力）
5. Phase 3: 策略 Skills 实现（3-4 天）
6. Phase 4: Decision Agent 实现（2-3 天）
7. Phase 5: Execution Agent 实现（3-4 天）

### 第三阶段（调度集成）
8. Phase 6: 调度器与集成（2-3 天）
9. Phase 7: 测试与部署（3-5 天）

**总预计时间**: 20-28 个工作日（约 1 个月）

---

## 关键里程碑

- ✅ **M1**: 架构设计完成（2026-05-03）
- ⏳ **M2**: 数据库实现完成（预计 2026-05-08）
- ⏳ **M3**: Decision Agent 完成（预计 2026-05-15）
- ⏳ **M4**: Execution Agent 完成（预计 2026-05-22）
- ⏳ **M5**: 系统联调完成（预计 2026-05-29）
- ⏳ **M6**: 模拟盘测试完成（预计 2026-06-05）