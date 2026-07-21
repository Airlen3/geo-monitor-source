"""乘风GEO监测系统 - 主应用"""
import asyncio
import json
import os
import time
import uuid
from datetime import datetime, date
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from config import SERVER_PORT
from database import init_db, save_result, get_summary, get_filtered_history, get_detail, get_latest_run_date, clear_all_data, get_conn
from api_callers import query_and_analyze
import keyword_manager
import project_manager


# ============================================================
# 全局状态 - 后台监测任务
# ============================================================
monitor_tasks = {}


async def run_monitor_background(task_id: str, keywords_to_run):
    """后台执行全量监测"""
    task_info = monitor_tasks[task_id]
    task_info["status"] = "running"
    task_info["start_time"] = time.time()
    today = date.today().isoformat()
    results = []

    # deepseek 暂时隐藏，保留代码和API Key，恢复时取消注释
    platforms_to_run = [
        # "deepseek",
        "doubao"
    ]
    total_queries = len(keywords_to_run) * len(platforms_to_run)
    completed = 0
    sem = asyncio.Semaphore(10)

    async def run_one(query, platform):
        nonlocal completed
        async with sem:
            try:
                result = await asyncio.wait_for(query_and_analyze(query, platform), timeout=180)
                is_error = bool(result.get("error")) and not result.get("answer_text")
                if not is_error:
                    save_result(
                        task_id=0, query=query, platform=platform,
                        run_date=today,
                        answer_text=result.get("answer_text", "") or "",
                        brand_mentioned=result["brand_mentioned"],
                        mention_position=result.get("mention_position", {}),
                        mention_sentiment=result.get("mention_sentiment", "neutral"),
                        cited_source=result.get("cited_source", {}),
                        raw_response=result.get("raw_response", "") or ""
                    )
                results.append({
                    "query": query, "platform": platform,
                    "brand_mentioned": result["brand_mentioned"],
                    "sentiment": result.get("mention_sentiment", "neutral"),
                    "error": result.get("error", "")
                })
            except asyncio.TimeoutError:
                results.append({"query": query, "platform": platform, "brand_mentioned": False, "error": "超时跳过（180秒）"})
            except Exception as e:
                results.append({"query": query, "platform": platform, "brand_mentioned": False, "error": str(e)})
            completed += 1
            task_info["progress"] = completed
            task_info["total"] = total_queries

    all_coros = []
    for q in keywords_to_run:
        for plat in platforms_to_run:
            all_coros.append(run_one(q, plat))
    await asyncio.gather(*all_coros)

    task_info["status"] = "completed"
    task_info["results"] = results
    task_info["end_time"] = time.time()
    while len(monitor_tasks) > 2:
        oldest = list(monitor_tasks.keys())[0]
        if oldest != task_id:
            del monitor_tasks[oldest]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="乘风GEO监测系统", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")
os.makedirs("templates", exist_ok=True)
os.makedirs("static", exist_ok=True)


# 添加中间件，禁止缓存HTML页面
@app.middleware("http")
async def no_cache_middleware(request: Request, call_next):
    response = await call_next(request)
    content_type = response.headers.get("content-type", "")
    if "text/html" in content_type:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


@app.get("/api/run")
async def run_monitoring():
    """触发后台全量监测"""
    keywords = project_manager.get_current_keywords()
    if not keywords:
        return {"status": "error", "message": "当前项目没有关键词"}
    task_id = str(uuid.uuid4())[:8]
    platforms = ["doubao"]  # deepseek 暂时隐藏，恢复时改此列表
    monitor_tasks[task_id] = {
        "status": "starting", "progress": 0,
        "total": len(keywords) * len(platforms), "results": [], "start_time": None
    }
    asyncio.create_task(run_monitor_background(task_id, keywords))
    return {"status": "accepted", "task_id": task_id, "message": "监测已启动"}


@app.get("/api/run-status/{task_id}")
async def run_status(task_id: str):
    """查询后台监测任务状态"""
    if task_id not in monitor_tasks:
        return {"status": "not_found"}
    task = monitor_tasks[task_id]
    elapsed = 0
    if task["start_time"]:
        elapsed = int(time.time() - task["start_time"])
    return {
        "status": task["status"],
        "progress": task["progress"],
        "total": task["total"],
        "elapsed_seconds": elapsed,
        "percent": round(task["progress"] / task["total"] * 100, 1) if task["total"] > 0 else 0
    }


@app.get("/api/run-latest-status")
async def run_latest_status():
    """查询最新一次监测的状态"""
    # 找到最后一个创建的任务
    if not monitor_tasks:
        return {"status": "none", "message": "尚未执行过监测"}
    latest_task_id = list(monitor_tasks.keys())[-1]
    task = monitor_tasks[latest_task_id]
    elapsed = 0
    if task["start_time"]:
        elapsed = int(time.time() - task["start_time"])
    total_mentioned = sum(1 for r in task.get("results", []) if r.get("brand_mentioned"))
    deepseek_ok = sum(1 for r in task.get("results", []) if r["platform"] == "deepseek" and not r.get("error"))
    doubao_ok = sum(1 for r in task.get("results", []) if r["platform"] == "doubao" and not r.get("error"))

    return {
        "task_id": latest_task_id,
        "status": task["status"],
        "progress": task["progress"],
        "total": task["total"],
        "elapsed_seconds": elapsed,
        "percent": round(task["progress"] / task["total"] * 100, 1) if task["total"] > 0 else 0,
        "total_mentioned": total_mentioned,
        "deepseek_completed": deepseek_ok,
        "doubao_completed": doubao_ok
    }


@app.get("/api/dashboard")
async def dashboard():
    """获取仪表盘数据"""
    # 获取当前项目的品牌和关键词
    current_pid = project_manager.get_current_project()
    current_projects = project_manager.get_all_projects()
    current_project_info = current_projects.get("projects", {}).get(current_pid, {})
    current_project_name = current_project_info.get("name", current_pid)
    current_brand = project_manager.get_current_brand()
    current_keywords = project_manager.get_current_keywords()
    current_kw_set = set(current_keywords)

    # 最新一次运行日期
    latest = get_latest_run_date()
    if not latest or not current_kw_set:
        return {"status": "empty", "brand": current_brand, "project_name": current_project_name}

    summary = get_summary(latest)
    # 过滤：只统计当前项目关键词的结果
    filtered_summary = [r for r in summary if r["query"] in current_kw_set]

    # 历史趋势也只统计当前项目
    history = get_filtered_history(current_keywords)
    doubao_history = get_filtered_history(current_keywords, "doubao")
    deepseek_history = get_filtered_history(current_keywords, "deepseek")

    total = len(current_keywords)
    mentioned = sum(1 for r in filtered_summary if r["brand_mentioned"])
    positive = sum(1 for r in filtered_summary if r.get("mention_sentiment") == "positive")
    negative = sum(1 for r in filtered_summary if r.get("mention_sentiment") == "negative")

    # 按平台统计（只算当前项目）
    platforms_data = {}
    for r in filtered_summary:
        plat = r["platform"]
        if plat not in platforms_data:
            platforms_data[plat] = {"total": 0, "mentioned": 0}
        platforms_data[plat]["total"] += 1
        if r["brand_mentioned"]:
            platforms_data[plat]["mentioned"] += 1

    return {
        "status": "ok",
        "date": latest,
        "total_keywords": total,
        "total_mentioned": mentioned,
        "mention_rate": round(mentioned / total * 100, 1) if total else 0,
        "brand": current_brand,
        "project_name": current_project_name,
        "positive": positive,
        "negative": negative,
        "platforms": platforms_data,
        "history": history,
        "doubao_history": doubao_history,
        "deepseek_history": deepseek_history
    }


@app.get("/api/detail")
async def detail(date: str = Query(None), platform: str = Query(None), query: str = Query(None)):
    """获取详细数据"""
    if not date:
        latest = get_latest_run_date()
        if not latest:
            return {"status": "empty"}
        date = latest
    results = get_detail(date, platform, query)
    return {"status": "ok", "date": date, "results": results}


@app.get("/api/keywords")
async def get_keywords():
    """获取当前监控的关键词列表"""
    kw = keyword_manager.get_keywords()
    brand = project_manager.get_current_brand()
    return {"keywords": kw, "total": len(kw), "brand": brand}


@app.get("/api/keywords/status")
async def get_keywords_status():
    """获取每个关键词在各平台的最新提及状态"""
    kw = keyword_manager.get_keywords()
    brand = project_manager.get_current_brand()
    latest = get_latest_run_date()
    if not latest:
        return {"keywords": kw, "total": len(kw), "status": {}, "brand": brand}

    # 查询每个关键词的最新提及状态
    conn = get_conn()
    c = conn.cursor()
    status = {}
    for k in kw:
        status[k] = {}
        for plat in ["deepseek", "doubao"]:
            c.execute("""
                SELECT brand_mentioned, mention_sentiment FROM search_results
                WHERE query = ? AND platform = ? AND run_date = ?
                ORDER BY id DESC LIMIT 1
            """, (k, plat, latest))
            row = c.fetchone()
            if row:
                status[k][plat] = {
                    "mentioned": bool(row["brand_mentioned"]),
                    "sentiment": row["mention_sentiment"] or "neutral"
                }
            else:
                status[k][plat] = {"mentioned": None, "sentiment": "neutral"}
    conn.close()
    return {"keywords": kw, "total": len(kw), "status": status, "date": latest, "brand": brand}


@app.get("/api/keywords/mention-text")
async def get_mention_text(
    keyword: str = Query(...),
    platform: str = Query(...),
    brand: str = Query("芭妃娅")
):
    """获取某个关键词在某平台的最新回答原文（DB为空时自动实时查询）"""
    latest = get_latest_run_date()
    if latest:
        conn = get_conn()
        c = conn.cursor()
        c.execute("""
            SELECT answer_text FROM search_results
            WHERE query = ? AND platform = ? AND run_date = ?
            ORDER BY id DESC LIMIT 1
        """, (keyword, platform, latest))
        row = c.fetchone()
        conn.close()
        if row and row["answer_text"]:
            # 用传入的品牌名重新分析是否提及
            from api_callers import analyze_response
            _, _, _, _ = analyze_response(row["answer_text"], keyword, brand)  # 重新分析
            brand_mentioned = brand in row["answer_text"]
            return {"status": "ok", "answer_text": row["answer_text"], "brand_mentioned": brand_mentioned}

    # DB无有效原文 → 实时查询（用传入的品牌名）
    result = await query_and_analyze(keyword, platform, brand_name=brand)
    answer = result.get("answer_text", "") or ""
    mentioned = result.get("brand_mentioned", False)
    # 存回DB
    today = date.today().isoformat()
    save_result(task_id=999, query=keyword, platform=platform, run_date=today,
                answer_text=answer, brand_mentioned=mentioned,
                mention_position=result.get("mention_position", {}),
                mention_sentiment=result.get("mention_sentiment", "neutral"),
                cited_source=result.get("cited_source", {}),
                raw_response=result.get("raw_response", ""))
    return {"status": "ok", "answer_text": answer, "brand_mentioned": mentioned, "realtime": True}


@app.post("/api/keywords/add")
async def add_keyword(request: Request):
    """添加关键词"""
    data = await request.json()
    keyword = data.get("keyword", "").strip()
    return keyword_manager.add_keyword(keyword)


@app.post("/api/keywords/delete")
async def delete_keyword(request: Request):
    """删除关键词"""
    data = await request.json()
    keyword = data.get("keyword", "").strip()
    return keyword_manager.delete_keyword(keyword)


@app.post("/api/data/clear")
async def clear_data():
    """清空所有监测数据"""
    clear_all_data()
    # 也清掉运行中的任务状态
    monitor_tasks.clear()
    return {"status": "ok", "message": "所有数据已清空"}


# ============================================================
# 项目管理 API
# ============================================================

@app.get("/api/projects")
async def get_projects():
    """获取所有项目列表"""
    return project_manager.get_all_projects()


@app.post("/api/projects/switch")
async def switch_project(request: Request):
    """切换到指定项目"""
    data = await request.json()
    pid = data.get("project_id", "")
    result = project_manager.switch_project(pid)
    if result["status"] == "ok":
        monitor_tasks.clear()
    return result


@app.post("/api/projects/create")
async def create_project(request: Request):
    """创建新项目"""
    body = await request.json()
    pid = body.get("project_id", "")
    name = body.get("name", "")
    brand = body.get("brand", "")
    keywords = body.get("keywords", [])
    result = project_manager.create_project(pid, name, brand, keywords)
    return result


@app.post("/api/projects/delete")
async def delete_project(request: Request):
    """删除项目"""
    body = await request.json()
    pid = body.get("project_id", "")
    result = project_manager.delete_project(pid)
    return result


@app.get("/api/custom-query")
async def custom_query(
    keyword: str = Query(..., description="自定义查询关键词"),
    platform: str = Query("all", description="deepseek / doubao / all"),
    brand: str = Query(None, description="要查询的品牌名，默认当前项目品牌")
):
    """自定义关键词查询 - 即时查询指定AI平台"""
    if not keyword.strip():
        return {"status": "error", "message": "请输入关键词"}
    if not brand:
        brand = project_manager.get_current_brand()

    platforms = ["deepseek", "doubao"] if platform == "all" else [platform]
    today = date.today().isoformat()
    results = []

    async def run_one(plat):
        try:
            result = await query_and_analyze(keyword.strip(), plat, brand_name=brand)
            # 只有查询芭妃娅时才存入数据库
            if brand.strip() == "芭妃娅":
                save_result(
                    task_id=999, query=result["query"],
                    platform=result["platform"], run_date=today,
                    answer_text=result.get("answer_text", ""),
                    brand_mentioned=result["brand_mentioned"],
                    mention_position=result.get("mention_position", {}),
                    mention_sentiment=result.get("mention_sentiment", "neutral"),
                    cited_source=result.get("cited_source", {}),
                    raw_response=result.get("raw_response", "")
                )
            return {
                "platform": plat, "query": keyword.strip(),
                "brand_mentioned": result["brand_mentioned"],
                "sentiment": result.get("mention_sentiment", "neutral"),
                "error": result.get("error", ""),
                "answer_text": result.get("answer_text", "")[:2000] if result.get("answer_text") else ""
            }
        except Exception as e:
            return {"platform": plat, "query": keyword.strip(), "brand_mentioned": False, "error": str(e), "answer_text": ""}

    results = await asyncio.gather(*[run_one(p) for p in platforms])
    return {"status": "ok", "keyword": keyword.strip(), "brand": brand.strip(), "results": list(results)}


# ============================================================
# 前端页面
# ============================================================

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """主仪表盘页面"""
    with open("templates/dashboard.html", "r", encoding="utf-8") as f:
        html = f.read()
    return HTMLResponse(html)


@app.get("/go/{project_id}")
async def go_project(project_id: str):
    """通过 URL 直接切换项目"""
    result = project_manager.switch_project(project_id)
    return RedirectResponse(url="/")


@app.get("/detail", response_class=HTMLResponse)
async def detail_page(request: Request):
    """详情页面"""
    with open("templates/detail.html", "r", encoding="utf-8") as f:
        html = f.read()
    return HTMLResponse(html)


# ============================================================
# 启动
# ============================================================
if __name__ == "__main__":
    import uvicorn
    print(f"🚀 芭妃娅GEO监测系统启动中...")
    kw_count = len(project_manager.get_current_keywords())
    print(f"📊 当前项目: {project_manager.get_current_brand()}，{kw_count} 个关键词，覆盖 DeepSeek / 豆包")
    print(f"🌐 访问地址: http://localhost:{SERVER_PORT}")
    uvicorn.run(app, host="0.0.0.0", port=SERVER_PORT, log_level="info")
