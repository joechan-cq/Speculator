# Speculator

基于 AI 的 A 股量化交易平台，整合新闻情绪分析、K 线预测、Agent 决策与 Android 设备自动化交易。

## 快速开始

```bash
# 安装 Python 依赖
pip install -r requirements.txt

# 安装前端依赖
cd frontend && npm install && cd ..

# 启动所有服务（需要 Redis 已运行）
./scripts/start-all.sh      # macOS/Linux
./scripts/win-start-all.ps1 # Windows
```

访问地址：
- **前端管理界面**：http://localhost:3088
- **API 文档**：http://localhost:8188/docs

详细安装步骤见 [QUICKSTART.md](QUICKSTART.md)

---

## 功能模块

| 模块 | 说明 |
|------|------|
| 新闻采集 | 定时采集个股/板块/市场新闻，支持任务配置管理 |
| 情绪分析 | 调用 LLM 对新闻打情绪标签（正面/中性/负面）和评分 |
| 市场数据 | 统一封装 AKShare，支持 K 线/财报/行业/资金流等数据 |
| 行情数据仓 | 本地 parquet 分层存储 kline/valuation/block_trade，盘后 Celery Beat 自动落地 |
| K 线预测 | 基于 Kronos 时序模型预测未来价格走势 |
| AI 智能体 | ReAct 框架，支持日报生成、个股分析、自动交易三种 Agent |
| 自动交易 | 通过 ADB 控制 Android 设备实现可视化交易操作 |
| 系统监控 | 实时监控服务状态、任务队列、CPU/内存/磁盘 |
| 定时任务 | Celery Beat 调度盘后行情更新，前端可配置时间/开关（热重启 Beat 生效）|
| Web 管理 | Vue 3 前端，管理所有模块的启停、配置与数据查看 |

---

## 交易策略

详见 [`src/agents/trading_agent/skills/a_share_strategy.md`](src/agents/trading_agent/skills/a_share_strategy.md)

---

## 回测结果

数据范围 **20231106 → 20261023**（718 交易日 ≈ 36 个月），覆盖 2023Q4 熊市末段、2024Q2 底、2025 牛市、2026 高位震荡。kline 走后复权（hfq），支持增量前推，不用全量重拉。

### 策略体系（三档优先级 + 兜底）

主策略 `strategy_scan` 按**三档优先级**填充 **每日最多 3 只** 仓位名额：

| 优先级 | 策略 | 口径 | 排序 | 持仓窗口 |
|---|---|---|---|---|
| **#1** | 短持深度 | s_val≥1 & s_div≥1 & s_rsi≥1 + rsi14<26 + pb_pct≤60 | rsi14 升序 | T+3-T+5 |
| **#2** | 短持标准 | s_val≥1 & s_div≥1 & s_rsi≥1 + 26≤rsi14<30 + pb_pct≤60 | **PE 分位升序** | T+3-T+5 |
| **#3** | 钻石（补位）| s_lhb≥1 & s_val≥1 & s_macd≥1 & s_rsi≥1 | 信号总和降序 | T+5-T+10 |

主策略三档均空时走兜底：**7.4 避险（601899 单票）** → **7.3 抄底 B** → WAKEUP。

---

### 全时段表现（close→close 死持口径）

| 策略 | n | T+3 WR / AVG | T+5 WR / AVG | T+10 WR / AVG | T+10 PL |
|---|---|---|---|---|---|
| **#1 短持深度** | 337 | 60.5% / +1.34% | 62.9% / +1.94% | **65.4%** / **+4.51%** | **2.25** |
| **#2 短持标准** | 420 | 55.2% / +0.46% | 61.9% / +1.21% | 64.6% / +2.88% | 1.74 |
| **#3 钻石** | 1233 | 47.6% / +0.35% | 49.6% / +0.64% | 56.2% / +2.08% | 1.49 |
| **组合 Top-3 填充** | 1057 | 50.0% / +0.37% | 53.6% / +0.79% | 55.4% / +1.59% | 1.44 |
| 抄底 B | 1566 | 54.2% / +0.99% | 57.7% / +1.89% | **63.6%** / **+3.51%** | 1.52 |
| 避险 601899（T+20）| 718 | — | — | **52.8%** / **+2.69%** | **1.69** |

\* 避险 T+20 + -8% 止损，窗口不同

### 2 周滑动窗口稳定性（**WR>50% 窗口占比**）

| 策略 | T+3 | T+5 | T+10 |
|---|---|---|---|
| #1 短持深度 | **67.7%** | 54.8% | 51.6% |
| **#2 短持标准** | 54.3% | **71.7%** 🏆 | **63.0%** 🏆 |
| #3 钻石 | 39.7% | 43.6% | 48.7% |
| 组合 Top-3 | 53.2% | 58.5% | 47.9% |
| 抄底 B | 42.0% | 50.0% | 54.3% |
| 避险 601899（T+20）| — | — | **52.1%** |

### 关键洞察

- **#2 短持标准成为新王**：T+5 滑窗稳定性 **71.7%**、T+10 **63.0%**，全时段数据 T+10 WR 64.6% / AVG +2.88% / PL 1.74 —— 日均 0.58 只的频率加上最高稳定性，最适合做主力建仓
- **#1 短持深度收益王**：T+10 AVG +4.51% / PL **2.25** 仍是单笔收益最高的策略，但日均 0.47 只偏稀疏
- **钻石 T+3/T+5 低于 50% —— 不该做短线**，滑窗稳定性仅 40-49%，只作为三档补位
- **抄底 B 显著提升**：扩展到 718 日后 T+10 WR 63.6% / AVG +3.51% / PL 1.52 —— 稳定性从原 47% 升到 54%，兜底作用更可靠
- **避险 601899 实际表现超预期**：718 日模拟每日买入持 T+20 + -8% 止损，**WR 52.8% / AVG +2.69% / PL 1.69 / 稳定性 52.1%**，全维度正收益（原担心的"尾部对冲式亏多赚大"没在数据里体现得像预期那么极端）
- **原避险白名单 3 只减为 1 只**（仅 **601899**）：603993 收益偏态严重、000975 全维度最差，统一剔除

### 实战预估

- 主策略日均 ~1.5 只命中（组合 Top-3 回测日均 1.47）
- #1 短持深度：日均 0.47 只（每周 2 次机会）
- #2 短持标准：日均 0.58 只（主力建仓来源）
- #3 钻石：日均 1.72 只，但多数在前两档已填满时**不进入建仓**（真正补位日均 <0.5 只）
- 抄底 B 触发：主策略无命中时兜底（日均 2.18 只，每周 11 只机会）
- 避险 601899 触发：大盘悲观时（rise_ratio<20% 或沪指 5 日累跌>3%，约 9% 日子）

---

## 怎么复跑回测

### 1. 准备数据仓（首次）

```bash
# 元数据：股票列表 + 交易日历
python -m src.backtest.data_warehouse.cli phase1

# K 线 + 资金流（最慢，~2.5 小时，3195 只主板股）
python -m src.backtest.data_warehouse.cli phase2

# 龙虎榜 + 大宗 + 估值 + 板块资金流合成 + 行业映射
python -m src.backtest.data_warehouse.cli phase3
```

### 2. 扩窗口（前推 X 个月历史）

改 `src/backtest/data_warehouse/config.py`：
- `BACKTEST_START_DATE` → 新回测起点
- `FETCH_START_DATE` → 比 BACKTEST_START 早约 2 个月（给 MA20 / cum_pct_5d 的滑窗 buffer）
- `BLOCK_TRADE_FETCH_START` → 比 BACKTEST_START 早约 3 个月

然后重新跑 phase2 + phase3。kline **增量前推**（hfq 口径可拼接）：

```bash
python -m src.backtest.data_warehouse.cli kline  # 只补前段，不重拉
```

### 3. 跑 scorer（算每日每股的信号 + T+N 收益）

```bash
python -m src.backtest.scorer.full_window  # ~60 分钟
# 产出：backtest_data/results/scores/YYYYMMDD.parquet（每日一个）
# 已存在的日子会 skip，前推时只跑新加的日子
```

### 4. 生成报告

```bash
python -m src.backtest.report.rolling_report
# 产出:
# - backtest_data/results/report/rolling_report.md  （四策略全时段 + 2 周滑窗汇总）
# - backtest_data/results/report/hits_*.csv         （每策略命中明细）
```

### 回测口径说明

- **全时段统计**：按每条命中 (symbol, signal_date) 算 T+N 收益，close→close 死持（不含止盈止损动态退出）
- **2 周滑动窗口**：窗口 = 10 交易日，步长 5 日（半重叠）；每窗口算 WR/AVG/PL，看跨窗口稳定性
- **钻石 / 短持 / 抄底**：从 `scores/*.parquet` 筛，收益用 `r_3d / r_5d / r_10d` 字段（signal_date close → signal_date+N close）
- **避险**：独立逻辑，模拟白名单股每日 T 日 close 买入、T+20 close 卖出 OR 期间 low ≤ -8% 止损
- **复权**：kline 走后复权（hfq），因为前复权（qfq）的 close 随拉取终点动态调整，无法增量；hfq 和 qfq 的涨跌幅/振幅/MA 比值完全一致，对策略结论无影响

**注意**：`backtest_data/` 目录被 `.gitignore`，不随代码分发。首次运行必须自己跑 phase1-3 建仓。

---

## 文档目录

- [系统架构](docs/architecture.md) — 模块结构、技术栈、数据流
- [AI 智能体](docs/agents.md) — Agent 框架、工具列表、交易 Agent 详解
- [API 参考](docs/api.md) — REST 接口与 WebSocket 事件
- [开发指南](docs/development.md) — 前后端开发环境配置
- [配置参考](config/README.md) — config.yaml 所有配置项说明
- [A 股策略](src/agents/trading_agent/skills/a_share_strategy.md) — 完整交易策略文档

---

## 技术栈

**后端**：Python 3.11 · FastAPI · Celery · Redis · SQLAlchemy · SQLite · ruamel.yaml

**前端**：Vue 3 · Vite · Tailwind CSS v4 · Radix Vue

**AI/ML**：OpenAI-compatible LLM API · Kronos 时序模型 · AKShare

**数据**：AKShare · Tushare（历史资金流）· 东财 `stock_value_em`（估值）

---

## 免责声明

本项目仅供学习研究，不构成任何投资建议。自动化交易存在资金损失风险，请在模拟盘充分测试后使用。回测结果不代表未来收益。请遵守 AKShare、Tushare 等数据源的使用条款。
