#!/usr/bin/env python3
"""
回填近 30 个交易日的历史快照（一次性运行）
用法: python3 backfill.py
"""

import time
from datetime import datetime, timedelta
from collect import collect, fetch_pool

def get_candidate_dates(n=45) -> list[str]:
    dates = []
    d = datetime.now() - timedelta(days=1)
    while len(dates) < n:
        if d.weekday() < 5:
            dates.append(d.strftime("%Y%m%d"))
        d -= timedelta(days=1)
    return dates

def is_trading_day(date_str: str) -> bool:
    """通过 zt_pool 是否有数据来判断是否交易日"""
    items, status = fetch_pool("zt", date_str)
    return status in ("ok", "empty") and status != "error"

if __name__ == "__main__":
    print("回填近 30 个交易日快照...")
    candidates = get_candidate_dates(45)
    done = 0
    for ds in candidates:
        if done >= 30:
            break
        print(f"\n--- {ds} ---")
        collect(ds)
        done += 1
        time.sleep(0.5)
    print(f"\n完成，共回填 {done} 个交易日")
