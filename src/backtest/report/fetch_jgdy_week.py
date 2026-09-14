"""直接调东财 datacenter API，只拉指定周的机构调研明细。

- 服务器端 filter：RECEIVE_START_DATE 在 [start, end] 之间
- 每页 sleep 4s 避免限流
- 断点续传：已抓页数落到临时 pkl，出错重跑从断点继续
"""
from __future__ import annotations

import pickle
import time
from pathlib import Path

import pandas as pd
import requests

START = "2026-08-10"
END = "2026-08-17"
PAGE_SIZE = 50
SLEEP = 4.0

OUT_DIR = Path("/Users/joechan/Desktop/Github/Speculator/backtest_data")
OUT_PARQUET = OUT_DIR / f"jgdy_raw_{START.replace('-', '')}_{END.replace('-', '')}.parquet"
CKPT = OUT_DIR / f"jgdy_ckpt_{START.replace('-', '')}_{END.replace('-', '')}.pkl"

URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
BASE_PARAMS = {
    "sortColumns": "NOTICE_DATE,RECEIVE_START_DATE,SECURITY_CODE,NUMBERNEW",
    "sortTypes": "-1,-1,1,-1",
    "pageSize": str(PAGE_SIZE),
    "reportName": "RPT_ORG_SURVEY",
    "columns": "SECUCODE,SECURITY_CODE,SECURITY_NAME_ABBR,NOTICE_DATE,RECEIVE_START_DATE,"
               "RECEIVE_OBJECT,RECEIVE_PLACE,RECEIVE_WAY_EXPLAIN,INVESTIGATORS,RECEPTIONIST,ORG_TYPE",
    "quoteColumns": "f2~01~SECURITY_CODE~CLOSE_PRICE,f3~01~SECURITY_CODE~CHANGE_RATE",
    "quoteType": "0",
    "source": "WEB",
    "client": "WEB",
    "filter": f"(IS_SOURCE=\"1\")(RECEIVE_START_DATE>'{START}')(RECEIVE_START_DATE<='{END}')",
}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Referer": "https://data.eastmoney.com/",
}


def fetch_page(page: int) -> dict:
    p = dict(BASE_PARAMS, pageNumber=str(page))
    r = requests.get(URL, params=p, headers=HEADERS, timeout=15)
    r.raise_for_status()
    return r.json()


def main():
    pages = {}
    if CKPT.exists():
        pages = pickle.load(open(CKPT, "rb"))
        print(f"[resume] 已有 {len(pages)} 页缓存")

    # 探测总页数
    if 1 not in pages:
        j = fetch_page(1)
        if not j.get("result"):
            print(f"[fatal] 首页无 result: {j}")
            return
        pages[1] = j["result"]["data"] or []
        total = j["result"]["pages"]
        pickle.dump(pages, open(CKPT, "wb"))
        print(f"[page 1] total_pages={total} rows={len(pages[1])}")
    else:
        total = pickle.load(open(CKPT, "rb")).get("_total") or None
        if total is None:
            j = fetch_page(1)
            total = j["result"]["pages"]

    print(f"目标：{total} 页，需拉 {total - (len(pages) - (1 if '_total' in pages else 0))} 页")
    time.sleep(SLEEP)

    for p in range(1, total + 1):
        if p in pages:
            continue
        try:
            j = fetch_page(p)
            if not j.get("result"):
                print(f"[page {p}] 空 result，可能被限速: {str(j)[:120]}")
                pickle.dump(pages, open(CKPT, "wb"))
                return
            pages[p] = j["result"]["data"] or []
            print(f"[page {p}/{total}] rows={len(pages[p])}")
            pickle.dump(pages, open(CKPT, "wb"))
            time.sleep(SLEEP)
        except Exception as e:
            print(f"[page {p}] 异常 {type(e).__name__}: {e} → 已存断点")
            pickle.dump(pages, open(CKPT, "wb"))
            return

    # 合并
    rows = []
    for p in sorted(pages):
        rows.extend(pages[p])
    df = pd.DataFrame(rows)
    if df.empty:
        print("[final] 空 df")
        return
    df.columns = [c.upper() for c in df.columns]
    df.to_parquet(OUT_PARQUET)
    print(f"\n[done] {len(df)} 行 → {OUT_PARQUET}")
    print(df[["SECURITY_CODE", "SECURITY_NAME_ABBR", "RECEIVE_START_DATE"]].head())


if __name__ == "__main__":
    main()
