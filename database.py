"""数据库模块 - SQLite 存储"""
import sqlite3
import json
from datetime import datetime, date
from config import DB_PATH


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS search_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            platform TEXT NOT NULL,
            run_date TEXT NOT NULL,
            run_time TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS search_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL,
            query TEXT NOT NULL,
            platform TEXT NOT NULL,
            run_date TEXT NOT NULL,
            answer_text TEXT,
            brand_mentioned INTEGER DEFAULT 0,
            mention_position TEXT,
            mention_sentiment TEXT,
            cited_source TEXT,
            competitor_mentions TEXT,
            raw_response TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (task_id) REFERENCES search_tasks(id)
        );

        CREATE INDEX IF NOT EXISTS idx_results_date ON search_results(run_date);
        CREATE INDEX IF NOT EXISTS idx_results_query ON search_results(query);
        CREATE INDEX IF NOT EXISTS idx_results_platform ON search_results(platform);
        CREATE INDEX IF NOT EXISTS idx_results_brand ON search_results(brand_mentioned);
    """)
    conn.commit()
    conn.close()


def save_result(task_id, query, platform, run_date, answer_text,
                brand_mentioned, mention_position, mention_sentiment,
                cited_source, raw_response):
    conn = get_conn()
    c = conn.cursor()
    run_time = datetime.now().strftime("%H:%M:%S")
    c.execute("""
        INSERT INTO search_results
        (task_id, query, platform, run_date, answer_text, brand_mentioned,
         mention_position, mention_sentiment, cited_source, raw_response)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (task_id, query, platform, run_date, answer_text[:5000],
          int(brand_mentioned), json.dumps(mention_position, ensure_ascii=False),
          mention_sentiment, json.dumps(cited_source, ensure_ascii=False),
          raw_response[:10000] if raw_response else ""))
    conn.commit()
    conn.close()


def get_latest_run_date():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT MAX(run_date) as last_date FROM search_results")
    row = c.fetchone()
    conn.close()
    return row["last_date"] if row and row["last_date"] else None


def get_summary(run_date=None):
    """获取某天的所有监测结果摘要"""
    conn = get_conn()
    c = conn.cursor()
    if run_date:
        c.execute("""
            SELECT s.query, s.platform, s.brand_mentioned,
                   s.mention_position, s.mention_sentiment, s.cited_source,
                   s.run_date, r.total
            FROM search_results s
            LEFT JOIN (
                SELECT query, platform, COUNT(*) as total
                FROM search_results
                WHERE run_date = ?
                GROUP BY query, platform
            ) r ON s.query = r.query AND s.platform = r.platform
            WHERE s.run_date = ?
        """, (run_date, run_date))
    else:
        sub = "SELECT MAX(run_date) as md FROM search_results"
        c.execute(f"""
            SELECT s.query, s.platform, s.brand_mentioned,
                   s.mention_position, s.mention_sentiment, s.cited_source,
                   s.run_date
            FROM search_results s
            WHERE s.run_date = (SELECT md FROM ({sub}))
        """)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def clear_all_data():
    """清空所有监测数据"""
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM search_results")
    c.execute("DELETE FROM search_tasks")
    conn.commit()
    conn.close()


def get_history(platform=None):
    """获取历史趋势数据"""
    conn = get_conn()
    c = conn.cursor()
    if platform:
        c.execute("""
            SELECT run_date, platform,
                   SUM(brand_mentioned) as mentions,
                   COUNT(*) as total
            FROM search_results
            WHERE platform = ?
            GROUP BY run_date, platform
            ORDER BY run_date
        """, (platform,))
    else:
        c.execute("""
            SELECT run_date, platform,
                   SUM(brand_mentioned) as mentions,
                   COUNT(*) as total
            FROM search_results
            GROUP BY run_date, platform
            ORDER BY run_date
        """)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def clear_all_data():
    """清空所有监测数据"""
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM search_results")
    c.execute("DELETE FROM search_tasks")
    conn.commit()
    conn.close()


def get_detail(run_date, platform, query=None):
    """获取某天某平台的详细结果"""
    conn = get_conn()
    c = conn.cursor()
    if query:
        c.execute("""
            SELECT * FROM search_results
            WHERE run_date = ? AND platform = ? AND query = ?
            ORDER BY id
        """, (run_date, platform, query))
    else:
        c.execute("""
            SELECT * FROM search_results
            WHERE run_date = ? AND platform = ?
            ORDER BY query
        """, (run_date, platform))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def clear_all_data():
    """清空所有监测数据"""
    conn = get_conn()
    c = conn.cursor()
    c.execute("DELETE FROM search_results")
    c.execute("DELETE FROM search_tasks")
    conn.commit()
    conn.close()


def get_filtered_history(keywords, platform=None):
    if not keywords:
        return []
    conn = get_conn()
    c = conn.cursor()
    ph = ",".join("?" for _ in keywords)
    sql = f"SELECT run_date, platform, SUM(brand_mentioned) as mentions, COUNT(*) as total FROM search_results WHERE query IN ({ph})"
    params = list(keywords)
    if platform:
        sql += " AND platform = ?"
        params.append(platform)
    sql += " GROUP BY run_date, platform ORDER BY run_date"
    c.execute(sql, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]
