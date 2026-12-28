"""
Speculator 根包初始化

集中处理全局兼容性配置，任何 src.* 模块导入时都会先执行这里。
"""
import builtins

import pandas as pd


# akshare 部分同花顺接口（stock_rank_ljqd_ths / cxfl / cxsl 等）在抓不到表格时
# 直接调用裸 exit()，抛出的 SystemExit 是 BaseException，穿透所有
# `except Exception` 兜底，沿事件循环上抛导致整个 API 进程退出
# （2026-12-25 / 12-28 两次 10:45 唤醒任务挂掉服务的根因）。
# 这里把内置 exit/quit 替换为抛 RuntimeError，让既有的 except Exception
# 兜底正常生效：数据源降级为空池，而不是杀进程。
# 注意：sys.exit() 不受影响；项目自身代码没有使用裸 exit()/quit()。
def _blocked_exit(code=0):
    raise RuntimeError(f"第三方库调用了 exit({code!r})，已拦截以免杀死服务进程")


builtins.exit = _blocked_exit
builtins.quit = _blocked_exit

# pandas 3.0 默认字符串列为 PyArrow 后端，.str.replace(regex=True) 走 RE2 引擎，
# 不支持 \u3000 这类转义，导致 akshare 内部（如 stock_news_em）报
# "Invalid regular expression: invalid escape sequence: \u"。
# 切回 Python 后端，使字符串正则使用标准 re 引擎。
pd.options.mode.string_storage = "python"
