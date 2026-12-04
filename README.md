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

数据范围 **20230807 → 20261125**（800 交易日 ≈ 40 个月），覆盖 2023Q3 熊市尾段、2024Q2 底、2025 牛市、2026 高位震荡。kline 走后复权（hfq），支持增量前推，不用全量重拉。

**股息率口径**：scorer 和生产均使用 `dv_ttm`（滚动 12 个月股息率）+ **5% 门槛**（对齐生产 strategy_scan）。3% 门槛会纳入周期股/消费股的"假高股息"，WR 从 62% 降至 55%。

### 策略体系（三档优先级 + 兜底）

主策略 `strategy_scan` 按**三档优先级**填充 **每日最多 3 只** 仓位名额（工具内部按 deep>standard>middle_value 做了同股去重）：

| 优先级 | 策略 | 口径 | 排序 | 持仓窗口 |
|---|---|---|---|---|
| **#1** | 短持深度 | s_val≥1 & s_div≥1 & s_rsi≥1 + rsi14<26 + pb_pct≤60 + **s_block≠1** | rsi14 升序 | T+3-T+5 阶梯 |
| **#2** | 短持标准 | s_val≥1 & s_div≥1 & s_rsi≥1 + 26≤rsi14<30 + pb_pct≤60 + **s_block≠1** | **PE 分位升序** | T+3-T+5 阶梯 |
| **#3** | 中持深值 | s_div≥1 + pe_pct<10 + 26≤rsi14<35（不要求 PB，**不剔 s_block**）| **PE 分位升序** | **T+10 死持** |

主策略三档均空时走兜底：**7.4 避险（农行/建行/工行/长电 4 只）** → **7.3 抄底 B（连跌熊市禁用）** → WAKEUP。

---

### 全时段表现（close→close 死持口径）

| 策略 | n | T+3 WR / AVG | T+5 WR / AVG | T+10 WR / AVG | T+10 PL |
|---|---|---|---|---|---|
| **#1 短持深度** | 413 | **55.0%** / +1.06% | **60.2%** / +1.76% | **65.0%** / **+4.74%** | **2.72** 🏆 |
| **#2 短持标准** | 443 | 54.4% / +0.42% | 56.8% / +0.97% | 60.1% / +2.86% | 1.82 |
| **#3 中持深值** | **1495** | 52.3% / +0.31% | 55.0% / +0.78% | **56.3%** / **+2.13%** | 1.71 |
| **组合 Top-3 填充** | 1102 | 49.5% / +0.21% | 52.3% / +0.55% | 54.2% / +1.19% | 1.35 |
| 抄底 B | 1884 | 53.0% / +0.77% | 56.6% / +1.49% | **59.9%** / **+2.56%** | 1.33 |
| 避险（T+20，4 只合计）| 3196 | — | — | **64.2%** / +2.02% | 1.57 |

\* 避险 T+20 + -8% 止损，窗口不同

### 2 周滑动窗口稳定性（**WR>50% 窗口占比**）

| 策略 | T+3 | T+5 | T+10 |
|---|---|---|---|
| **#1 短持深度** | 52.8% | 52.8% | **55.6%** |
| **#2 短持标准** | 48.9% | **61.7%** 🏆 | 57.4% |
| **#3 中持深值** | **59.3%** 🏆 | 57.1% | 53.3% |
| **组合 Top-3** | 50.0% | 54.2% | 54.7% |
| 抄底 B | 52.4% | 50.8% | 47.6% |
| 避险 4 只合计（T+20）| — | — | **65.2%** 🏆 |

### 关键洞察

- **#1 短持深度是收益王**：T+10 WR **65.0%** / AVG **+4.74%** / PL **2.72** —— 加 `s_block≠1` 反指过滤后，PL 从 1.98 提升到 2.72，接近 #1 历史最佳
- **#2 短持标准**：T+10 WR 60.1% / AVG +2.86% / PL 1.82，T+5 滑窗稳定性 **61.7%** 最稳
- **#3 中持深值**：T+10 WR 56.3% / AVG +2.13% / PL **1.71**，日均 1.87（全集）；T+3 滑窗稳定性 **59.3%** 最高，**填补"每日有命中"的空缺**
- **大宗交易活跃是 #1/#2 的反指**：深度超卖股大宗活跃=减持/出货，剔除后 T+5 WR +2.3pct、PL 从 1.36 升至 1.82；但对 #3 中持深值不剔（温和超卖+大宗=机构吸筹）
- **组合 Top-3（三档去重填充）**：T+10 WR 54.2% / AVG +1.19% / PL 1.35，日均 1.39 只建仓
- **抄底 B 兜底**：T+10 WR 59.9% / AVG +2.56% / PL 1.33，n=1884（熊市禁触发后样本应会减少）
- **避险白名单真·低 Beta**：农行 601288 + 建行 601939 + 工行 601398 + 长电 600900 共 4 只，WR **64.2%** / AVG +2.02% / PL 1.57 / T+20 稳定性 **65.2%** —— 熊市下跟跌极少
- **熊市禁抄底**：rise_ratio_5d < 30% 或沪指 5 日跌 > 3% 时，7.3 抄底强制禁用（深度熊市下大阳线是诱多）

### 实战预估

- 主策略日均 ~1.39 只命中（组合 Top-3 三档去重后）
- #1 短持深度：日均 0.52 只（剔 s_block 后 vs 原 0.71，但 PL 从 1.98→2.72）
- #2 短持标准：日均 0.55 只
- #3 中持深值：日均 1.87（全集）/ ~0.65（在三档组合里的净贡献）
- 抄底 B 触发：主策略无命中时兜底（日均 2.36 只，每周 ~12 只机会）
- 避险 4 只触发：大盘悲观时（rise_ratio<20% 或沪指 5 日累跌>3%，约 9% 日子）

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
- **短持两档 / 抄底**：从 `scores/*.parquet` 筛，收益用 `r_3d / r_5d / r_10d` 字段（signal_date close → signal_date+N close）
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
