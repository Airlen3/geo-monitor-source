"""关键词管理模块 — 基于当前项目的关键词管理"""
import project_manager


def get_keywords():
    """获取当前项目的关键词列表"""
    return project_manager.get_current_keywords()


def add_keyword(keyword):
    """添加一个新关键词到当前项目（去重）"""
    keyword = keyword.strip()
    if not keyword:
        return {"status": "error", "message": "关键词不能为空"}

    pid = project_manager.get_current_project()
    keywords = project_manager.get_current_keywords()
    if keyword in keywords:
        return {"status": "error", "message": "关键词已存在"}
    keywords.append(keyword)
    project_manager.update_project_keywords(pid, keywords)
    return {"status": "ok", "keywords": keywords, "total": len(keywords)}


def delete_keyword(keyword):
    """从当前项目删除一个关键词"""
    keyword = keyword.strip()
    pid = project_manager.get_current_project()
    keywords = project_manager.get_current_keywords()
    if keyword not in keywords:
        return {"status": "error", "message": "关键词不存在"}
    keywords.remove(keyword)
    project_manager.update_project_keywords(pid, keywords)
    return {"status": "ok", "keywords": keywords, "total": len(keywords)}
