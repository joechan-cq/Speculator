# 系统初始化文档

## 概述

本系统采用统一的初始化架构，确保系统启动时所有必要的组件都被正确初始化。

## 初始化流程

### 1. 系统启动时的自动初始化

当 API 服务启动时，会自动执行以下初始化步骤：

```
services/api/app.py (startup_event)
    └─> services/system_init.py (SystemInitializer.initialize_all())
         ├─> 步骤 1: init_database()      - 初始化数据库表结构
         ├─> 步骤 2: init_default_tasks() - 创建默认任务配置（可选）
         └─> 步骤 3: load_tasks()         - 加载所有启用的任务
```

**流程说明：**

1. **数据库初始化** (`init_database`)
   - 创建所有必要的数据库表
   - 如果表已存在，则跳过创建
   - 这是系统启动的必要条件

2. **默认任务初始化** (`init_default_tasks`)
   - 检查系统中是否有任务配置
   - 如果没有，创建默认的情绪分析任务和采集任务
   - 这是可选步骤，失败不影响系统启动

3. **任务加载** (`load_tasks`)
   - 从数据库加载所有启用的任务到任务注册表
   - 创建任务实例并注册
   - 失败会记录日志，但系统仍可运行

### 2. 手动初始化工具

系统提供了两个独立的初始化脚本，用于首次部署或维护：

#### 2.1 数据库初始化脚本

**位置：** `scripts/init_database.py`

**用途：**
- 首次部署时创建数据库表
- 重置数据库（删除所有表后重新创建）

**使用方法：**

```bash
# 初始化数据库（如果表不存在则创建）
python scripts/init_database.py

# 重置数据库（警告：删除所有数据！）
python scripts/init_database.py --reset
```

**功能：**
- 创建所有必要的表结构
- 列出所有已创建的表
- 可选的完全重置功能

#### 2.2 任务初始化脚本

**位置：** `scripts/init_tasks.py`

**用途：**
- 创建默认任务配置
- 重置任务配置（删除所有任务后重新创建）

**使用方法：**

```bash
# 创建默认任务（如果不存在）
python scripts/init_tasks.py

# 重置任务配置（警告：删除所有任务！）
python scripts/init_tasks.py --reset
```

**功能：**
- 创建默认的情绪分析任务
- 创建默认的新闻采集任务
- 可选的完全重置功能

## 目录结构

```
Speculator/
├── services/
│   ├── system_init.py          # 统一的系统初始化模块
│   ├── api/
│   │   └── app.py              # API 应用入口（调用初始化）
│   └── tasks/
│       ├── registry.py         # 任务注册表
│       └── scheduler.py        # 任务调度器
├── scripts/
│   ├── init_database.py        # 数据库初始化脚本
│   └── init_tasks.py           # 任务初始化脚本
└── data/
    └── speculator.db                 # SQLite 数据库文件
```

## 核心模块说明

### services/system_init.py

**SystemInitializer 类** - 系统初始化的核心类

```python
class SystemInitializer:
    @staticmethod
    def init_database():
        """初始化数据库表结构"""
        
    @staticmethod
    def init_default_tasks():
        """初始化默认任务配置"""
        
    @staticmethod
    def load_tasks():
        """加载所有启用的任务到注册表"""
        
    @classmethod
    def initialize_all(cls):
        """执行完整的系统初始化流程"""
```

**使用场景：**
- API 启动时自动调用
- 其他服务需要初始化时调用

### scripts/init_database.py

**独立脚本** - 用于手动初始化数据库

**功能：**
- 调用 `src.storage.news_schema.get_schema()` 获取完整表结构
- 执行表创建语句
- 可选的数据库重置功能

### scripts/init_tasks.py

**独立脚本** - 用于手动初始化任务

**功能：**
- 检查现有任务配置
- 创建默认任务（如果不存在）
- 可选的任务重置功能

## 初始化顺序

系统启动时的完整初始化顺序：

```
1. FastAPI 应用启动
   ↓
2. startup_event 触发
   ↓
3. SystemInitializer.initialize_all()
   ├─> 3.1 init_database()
   │    └─> 创建表结构（如果不存在）
   ├─> 3.2 init_default_tasks()
   │    ├─> 检查情绪分析任务
   │    └─> 检查采集任务
   └─> 3.3 load_tasks()
        └─> 从数据库加载任务到注册表
   ↓
4. 启动任务调度器
   ↓
5. 注册 API 心跳
   ↓
6. 系统就绪
```

## 故障排查

### 数据库初始化失败

**症状：** 系统启动时报数据库相关错误

**解决方案：**
```bash
# 手动运行数据库初始化脚本
python scripts/init_database.py

# 查看详细错误信息
```

### 任务加载失败

**症状：** 系统启动成功，但任务队列为空

**解决方案：**
```bash
# 检查数据库中是否有任务配置
python scripts/init_tasks.py

# 查看服务日志
tail -f logs/services.log
```

### 重置整个系统

**警告：这将删除所有数据！**

```bash
# 1. 重置数据库
python scripts/init_database.py --reset

# 2. 创建默认任务
python scripts/init_tasks.py

# 3. 重启 API 服务
```

## 最佳实践

1. **首次部署**
   ```bash
   # 初始化数据库
   python scripts/init_database.py
   
   # 创建默认任务
   python scripts/init_tasks.py
   
   # 启动 API 服务
   python services/api/app.py
   ```

2. **日常维护**
   - 系统会自动处理初始化，无需手动干预
   - 只有在需要重置时才使用手动脚本

3. **开发环境**
   - 可以使用 `--reset` 参数快速重置环境
   - 建议在测试前备份重要数据

## 注意事项

1. **数据库文件位置**
   - 由配置文件中的 `config.database.path` 指定
   - 默认为 `data/speculator.db`

2. **任务配置持久化**
   - 所有任务配置都存储在数据库中
   - 重启后会自动加载

3. **初始化幂等性**
   - 所有初始化操作都是幂等的
   - 可以安全地多次运行

4. **错误处理**
   - 数据库初始化失败会阻止系统启动
   - 任务初始化失败只会记录警告
