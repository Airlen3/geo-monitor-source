#!/bin/bash
# 芭妃娅GEO监测系统 - 启动脚本
cd "$(dirname "$0")"
source venv/bin/activate
echo "🚀 芭妃娅GEO监测系统启动中..."
echo "📊 监控 21 个关键词，覆盖 DeepSeek / 豆包"
echo "🌐 访问地址: http://localhost:8866"
echo ""
python3 main.py
