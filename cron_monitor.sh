#!/bin/bash
# 芭妃娅GEO监测 - 每日自动执行脚本
# 由 crontab 调用，每天 08:00 执行
# 如果服务器没在运行，则静默退出（需要在终端手动启动）

SERVER_PORT=8866
LOG_FILE="$HOME/geo-monitor/cron_run.log"

# 检查服务器是否在运行
if curl -s "http://localhost:$SERVER_PORT/api/dashboard" > /dev/null 2>&1; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 开始执行每日监测..." >> "$LOG_FILE"
    RESPONSE=$(curl -s "http://localhost:$SERVER_PORT/api/run")
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 完成: $RESPONSE" >> "$LOG_FILE"
else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] 服务器未运行，跳过监测" >> "$LOG_FILE"
fi
