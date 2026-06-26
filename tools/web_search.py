"""
联网检索工具：优先用 ddgs（DuckDuckGo 的维护版），并指定中文地区，
让结果更相关。旧包 duckduckgo_search 已废弃，仅作兜底。
如需更高质量，可换 Tavily（需 key），保持返回结构一致即可。
"""
from config import RESULTS_PER_QUERY


def web_search(query, max_results=None):
    """对 query 联网检索，返回 [{'title','url','snippet'}]"""
    max_results = max_results or RESULTS_PER_QUERY
    try:
        try:
            from ddgs import DDGS                 # 新包名（推荐：pip install ddgs）
        except ImportError:
            from duckduckgo_search import DDGS     # 兼容旧包
        results = []
        with DDGS() as ddgs:
            # region 指定中文地区，让检索结果更贴合中文课题
            for r in ddgs.text(query, region="cn-zh", max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href") or r.get("url") or r.get("link", ""),
                    "snippet": r.get("body") or r.get("snippet", ""),
                })
        return results
    except Exception as e:
        return [{"title": "检索失败", "url": "", "snippet": f"搜索出错：{e}"}]
