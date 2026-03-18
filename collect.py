#!/usr/bin/env python3
"""
whyzt-snapshot: 每日涨停板池快照采集
数据源: push2ex.eastmoney.com（东方财富，全市场 A 股）
运行时间: 交易日 15:35 之后

存储: data/snapshots.db（SQLite）
  表 zt_pool     - 涨停股池每日快照
  表 zb_pool     - 炸板股池每日快照
  表 dt_pool     - 跌停股池每日快照
  表 collect_log - 采集记录
"""

import sqlite3
import requests
import json
import sys
from datetime import datetime, date

DB_PATH = "data/snapshots.db"
UT = "7eea3edcaed734bea9cbfc24409ed989"

POOLS = {
    "zt": {
        "url": "https://push2ex.eastmoney.com/getTopicZTPool",
        "params": {"ut": UT, "dpt": "wz.ztzt", "Pageindex": "0",
                   "pagesize": "10000", "sort": "fbt:asc"},
        "table": "zt_pool",
    },
    "zb": {
        "url": "https://push2ex.eastmoney.com/getTopicZBPool",
        "params": {"ut": UT, "dpt": "wz.ztzt", "Pageindex": "0",
                   "pagesize": "10000", "sort": "fbt:asc"},
        "table": "zb_pool",
    },
    "dt": {
        "url": "https://push2ex.eastmoney.com/getTopicDTPool",
        "params": {"ut": UT, "dpt": "wz.ztzt", "Pageindex": "0",
                   "pagesize": "10000", "sort": "fund:asc"},
        "table": "dt_pool",
    },
}


def init_db(conn: sqlite3.Connection):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS zt_pool (
        trade_date  TEXT NOT NULL,
        code        TEXT NOT NULL,
        name        TEXT,
        price       REAL,       -- 最新价（元）
        pct_chg     REAL,       -- 涨跌幅 %
        amount      REAL,       -- 成交额 元
        float_mv    REAL,       -- 流通市值 元
        total_mv    REAL,       -- 总市值 元
        turnover    REAL,       -- 换手率 %
        consec      INTEGER,    -- 连板数
        first_seal  TEXT,       -- 首次封板时间 HH:MM:SS
        last_seal   TEXT,       -- 最后封板时间 HH:MM:SS
        seal_fund   REAL,       -- 封板资金 元
        open_times  INTEGER,    -- 炸板次数
        industry    TEXT,       -- 行业
        zt_stat     TEXT,       -- 涨停统计 JSON {days, ct}
        PRIMARY KEY (trade_date, code)
    );

    CREATE TABLE IF NOT EXISTS zb_pool (
        trade_date  TEXT NOT NULL,
        code        TEXT NOT NULL,
        name        TEXT,
        price       REAL,
        zt_price    REAL,       -- 涨停价
        pct_chg     REAL,
        amount      REAL,
        float_mv    REAL,
        total_mv    REAL,
        turnover    REAL,
        first_seal  TEXT,
        open_times  INTEGER,    -- 炸板次数
        amplitude   REAL,       -- 振幅 %
        rise_speed  REAL,       -- 涨速
        industry    TEXT,
        zt_stat     TEXT,
        PRIMARY KEY (trade_date, code)
    );

    CREATE TABLE IF NOT EXISTS dt_pool (
        trade_date  TEXT NOT NULL,
        code        TEXT NOT NULL,
        name        TEXT,
        price       REAL,
        pct_chg     REAL,
        amount      REAL,
        float_mv    REAL,
        total_mv    REAL,
        pe_ratio    REAL,
        turnover    REAL,
        seal_fund   REAL,       -- 封单资金（买一）
        last_seal   TEXT,       -- 最后封板时间
        board_amount REAL,      -- 板上成交额
        consec_dt   INTEGER,    -- 连续跌停数
        open_times  INTEGER,    -- 开板次数
        industry    TEXT,
        PRIMARY KEY (trade_date, code)
    );

    CREATE TABLE IF NOT EXISTS collect_log (
        trade_date  TEXT NOT NULL,
        pool        TEXT NOT NULL,   -- zt/zb/dt
        count       INTEGER,
        status      TEXT,            -- ok/empty/error
        msg         TEXT,
        collected_at TEXT,
        PRIMARY KEY (trade_date, pool)
    );
    """)
    conn.commit()


def fmt_time(t: int | None) -> str | None:
    """92500 → '09:25:00'"""
    if t is None:
        return None
    s = str(t).zfill(6)
    return f"{s[:2]}:{s[2:4]}:{s[4:]}"


def insert_zt(conn, trade_date: str, pool: list):
    rows = []
    for item in pool:
        rows.append((
            trade_date,
            str(item.get("c", "")).zfill(6),
            item.get("n"),
            item.get("p", 0) / 1000,
            item.get("zdp"),
            item.get("amount"),
            item.get("ltsz"),
            item.get("tshare"),
            item.get("hs"),
            item.get("lbc"),
            fmt_time(item.get("fbt")),
            fmt_time(item.get("lbt")),
            item.get("fund"),
            item.get("zbc"),
            item.get("hybk"),
            json.dumps(item.get("zttj"), ensure_ascii=False) if item.get("zttj") else None,
        ))
    conn.executemany("""
        INSERT OR REPLACE INTO zt_pool VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()


def insert_zb(conn, trade_date: str, pool: list):
    rows = []
    for item in pool:
        rows.append((
            trade_date,
            str(item.get("c", "")).zfill(6),
            item.get("n"),
            item.get("p", 0) / 1000 if item.get("p") else None,
            item.get("ztp", 0) / 1000 if item.get("ztp") else None,
            item.get("zdp"),
            item.get("amount"),
            item.get("ltsz"),
            item.get("tshare"),
            item.get("hs"),
            fmt_time(item.get("fbt")),
            item.get("zbc"),
            item.get("zf"),
            item.get("zs"),
            item.get("hybk"),
            json.dumps(item.get("zttj"), ensure_ascii=False) if item.get("zttj") else None,
        ))
    conn.executemany("""
        INSERT OR REPLACE INTO zb_pool VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()


def insert_dt(conn, trade_date: str, pool: list):
    rows = []
    for item in pool:
        rows.append((
            trade_date,
            str(item.get("c", "")).zfill(6),
            item.get("n"),
            item.get("p", 0) / 1000 if item.get("p") else None,
            item.get("zdp"),
            item.get("amount"),
            item.get("ltsz"),
            item.get("tshare"),
            item.get("dtsyl"),
            item.get("hs"),
            item.get("fund"),
            fmt_time(item.get("lbt")),
            item.get("bscje"),
            item.get("lbc"),
            item.get("zbc"),
            item.get("hybk"),
        ))
    conn.executemany("""
        INSERT OR REPLACE INTO dt_pool VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()


def fetch_pool(pool_key: str, trade_date: str) -> tuple[list, str]:
    """返回 (pool_items, status)"""
    cfg = POOLS[pool_key]
    params = {**cfg["params"], "date": trade_date}
    sess = requests.Session()
    sess.trust_env = False
    try:
        r = sess.get(cfg["url"], params=params, timeout=15)
        d = r.json()
        if d.get("data") and d["data"].get("pool"):
            return d["data"]["pool"], "ok"
        return [], "empty"
    except Exception as e:
        return [], f"error: {e}"


def log(conn, trade_date: str, pool_key: str, count: int, status: str, msg: str = ""):
    conn.execute("""
        INSERT OR REPLACE INTO collect_log VALUES (?,?,?,?,?,?)
    """, (trade_date, pool_key, count, status, msg,
          datetime.now().isoformat(timespec="seconds")))
    conn.commit()


def collect(trade_date: str | None = None):
    if trade_date is None:
        trade_date = date.today().strftime("%Y%m%d")

    print(f"[whyzt-snapshot] 采集日期: {trade_date}")

    import os
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    for pool_key in ["zt", "zb", "dt"]:
        items, status = fetch_pool(pool_key, trade_date)
        count = len(items)
        print(f"  {pool_key}: {count} 条  [{status}]")

        if pool_key == "zt" and items:
            insert_zt(conn, trade_date, items)
        elif pool_key == "zb" and items:
            insert_zb(conn, trade_date, items)
        elif pool_key == "dt" and items:
            insert_dt(conn, trade_date, items)

        log(conn, trade_date, pool_key, count, status)

    conn.close()
    print(f"  → 存入 {DB_PATH}")


if __name__ == "__main__":
    date_arg = sys.argv[1] if len(sys.argv) > 1 else None
    collect(date_arg)
