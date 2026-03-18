#!/bin/bash
# 每个交易日 15:35 运行（北京时间，服务器需设 CST 时区）
# crontab 配置:
#   35 15 * * 1-5 /opt/whyzt-snapshot/cron.sh >> /opt/whyzt-snapshot/cron.log 2>&1
#
# 阿里云（中国，CST）直接用上面的时间
# DigitalOcean（新加坡，SGT=CST）也是同一时区，直接用

cd "$(dirname "$0")"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 开始采集..."
python3 collect.py
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 完成"
