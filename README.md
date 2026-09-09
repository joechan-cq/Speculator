# Speculator

基于 AI 的 A 股量化交易平台，整合新闻情绪分析、K 线预测与 Android 设备自动化交易。

## 快速开始

```bash
# 安装 Python 依赖
pip install -r requirements.txt

# 安装前端依赖
cd frontend && npm install && cd ..

# 启动所有服务（需要 Redis 已运行）
./scripts/start-all.sh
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
| K 线预测 | 基于 Kronos 时序模型预测未来价格走势 |
| AI 智能体 | ReAct 框架，支持日报生成、个股分析、自动交易三种 Agent |
| 自动交易 | 通过 ADB 控制 Android 设备实现可视化交易操作 |
| 系统监控 | 实时监控服务状态、任务队列、CPU/内存/磁盘 |
| Web 管理 | Vue 3 前端，管理所有模块的启停、配置与数据查看 |

---

## 文档目录

所有文档统一维护于 [`docs/`](docs/)：

- [系统架构](docs/architecture.md) — 模块结构、技术栈、数据流
- [AI 智能体](docs/agents.md) — Agent 框架、工具列表、交易 Agent 详解
- [API 参考](docs/api.md) — REST 接口与 WebSocket 事件
- [开发指南](docs/development.md) — 前后端开发环境配置
- [配置参考](config/README.md) — config.yaml 所有配置项说明
- [回测数据仓](backtest_data/README.md) — 回测系统的数据仓字段与来源说明

---

## 回测

验证 `src/agents/trading_agent/skills/a_share_strategy.md` 第 8.1 节打分制的入场信号 alpha。
数据仓在 `回测数据仓` 目录下，已拆成多个压缩卷，解压后项目中有 `backtest_data/` 目录即可进行回测。

### 执行

```bash
# 全窗口回测（91 交易日 × ~3200 主板股，Kronos 条件推理），约 2 小时
nohup python -m src.backtest.scorer.full_window > /tmp/bt_full.log 2>&1 &

# 跑完后生成报表（秒级）
python -m src.backtest.report.run_all
```

单天调试：`python -m src.backtest.scorer.single_day 20260710`

### 产出

- 每日打分明细：`backtest_data/results/scores/YYYYMMDD.parquet`
- 报表（`backtest_data/results/report/`）
  - `matrix.md` — 分数-收益矩阵 + 单调性检验
  - `threshold_sweep.md` — 阈值敏感性扫描（找最优入场分数）
  - `ablation.md` — 信号消融（每条打分信号的边际贡献）

---

## 技术栈

**后端**：Python 3.10 · FastAPI · Celery · Redis · SQLAlchemy · SQLite

**前端**：Vue 3 · Vite · Tailwind CSS v4 · Radix Vue

**AI/ML**：OpenAI-compatible LLM API · Kronos 时序模型 · AKShare

---

## 免责声明

本项目仅供学习研究，不构成任何投资建议。自动化交易存在资金损失风险，请在模拟盘充分测试后使用。请遵守 AKShare 等数据源的使用条款。
