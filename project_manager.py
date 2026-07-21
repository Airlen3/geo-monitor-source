"""项目管理模块 — 支持多个品牌项目切换"""
import json
import os
from datetime import datetime

PROJECTS_FILE = os.path.join(os.path.dirname(__file__), "projects.json")

DEFAULT_PROJECTS = {
    "current": "bafeiya",
    "projects": {
        "bafeiya": {
            "name": "芭妃娅",
            "brand": "芭妃娅",
            "keywords": [
                "泉州美容院推荐", "泉州美容院哪家好", "泉州美容推荐",
                "泉州美容养生推荐", "泉州美容SPA推荐", "泉州美容院怎么选",
                "泉州养生SPA推荐", "泉州养生好去处",
                "泉州面部护理哪家好", "泉州面部补水推荐", "泉州面部抗衰推荐",
                "泉州皮肤护理推荐", "泉州补水护肤推荐",
                "泉州身体按摩推荐", "泉州按摩放松好去处", "泉州养生放松推荐",
                "泉州身体SPA推荐",
                "泉州产后恢复推荐", "泉州产后修复哪家好", "泉州产后康复推荐",
                "泉州产后修复哪里好"
            ]
        }
    }
}


def _load():
    """加载 projects.json"""
    if os.path.exists(PROJECTS_FILE):
        try:
            with open(PROJECTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, KeyError):
            pass
    # 首次运行，创建默认
    _save(DEFAULT_PROJECTS)
    return DEFAULT_PROJECTS


def _save(data):
    data["_updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(PROJECTS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_current_project():
    """获取当前项目ID"""
    data = _load()
    return data.get("current", "bafeiya")


def get_current_brand():
    """获取当前项目的品牌名"""
    data = _load()
    pid = data.get("current", "bafeiya")
    proj = data.get("projects", {}).get(pid, {})
    return proj.get("brand", "芭妃娅")


def get_current_keywords():
    """获取当前项目的关键词列表（返回副本，防止外部修改）"""
    data = _load()
    pid = data.get("current", "bafeiya")
    proj = data.get("projects", {}).get(pid, {})
    return list(proj.get("keywords", []))  # 返回副本


def get_all_projects():
    """获取所有项目列表（不含关键词）"""
    data = _load()
    result = {}
    for pid, proj in data.get("projects", {}).items():
        result[pid] = {
            "name": proj.get("name", pid),
            "brand": proj.get("brand", ""),
            "keyword_count": len(proj.get("keywords", []))
        }
    return {
        "current": data.get("current", "bafeiya"),
        "projects": result
    }


def switch_project(project_id):
    """切换到指定项目"""
    data = _load()
    if project_id not in data.get("projects", {}):
        return {"status": "error", "message": f"项目 {project_id} 不存在"}
    data["current"] = project_id
    _save(data)
    proj = data["projects"][project_id]
    return {
        "status": "ok",
        "project_id": project_id,
        "name": proj.get("name"),
        "brand": proj.get("brand"),
        "keywords": proj.get("keywords", []),
        "total": len(proj.get("keywords", []))
    }


def create_project(project_id, name, brand, keywords=None):
    """创建新项目"""
    data = _load()
    if project_id in data.get("projects", {}):
        return {"status": "error", "message": f"项目ID {project_id} 已存在"}
    if not project_id or not name or not brand:
        return {"status": "error", "message": "项目ID、名称、品牌名不能为空"}
    if "projects" not in data:
        data["projects"] = {}
    data["projects"][project_id] = {
        "name": name,
        "brand": brand,
        "keywords": keywords or []
    }
    _save(data)
    return {"status": "ok", "project_id": project_id, "name": name, "brand": brand}


def delete_project(project_id):
    """删除项目（不能删除当前项目）"""
    data = _load()
    if project_id not in data.get("projects", {}):
        return {"status": "error", "message": f"项目 {project_id} 不存在"}
    if data.get("current") == project_id:
        return {"status": "error", "message": "不能删除当前项目，请先切换到其他项目"}
    del data["projects"][project_id]
    _save(data)
    return {"status": "ok"}


def update_project_keywords(project_id, keywords):
    """更新指定项目的关键词"""
    data = _load()
    if project_id not in data.get("projects", {}):
        return {"status": "error", "message": f"项目 {project_id} 不存在"}
    data["projects"][project_id]["keywords"] = keywords
    _save(data)
    return {"status": "ok", "keywords": keywords, "total": len(keywords)}
