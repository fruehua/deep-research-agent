"""
联网检索工具：优先用 ddgs（DuckDuckGo 的维护版），并指定中文地区，
让结果更相关。旧包 duckduckgo_search 已废弃，仅作兜底。
如需更高质量，可换 Tavily（需 key），保持返回结构一致即可。
"""
import time, random

from config import RESULTS_PER_QUERY, SEARCH_REGION, SEARCH_RETRIES


def web_search(query, max_results=None):
    """对 query 联网检索，返回 [{'title','url','snippet'}]。

    带指数退避重试：DuckDuckGo 免费接口会限流/偶发 TLS 失败，重试 + 抖动可
    显著降低“零结果”噪音（大样本评测时尤其重要），也提升生产环境健壮性。"""
    max_results = max_results or RESULTS_PER_QUERY
    last_err = None
    for attempt in range(SEARCH_RETRIES + 1):
        try:
            try:
                from ddgs import DDGS                 # 新包名（推荐：pip install ddgs）
            except ImportError:
                from duckduckgo_search import DDGS     # 兼容旧包
            results = []
            with DDGS() as ddgs:
                # region 默认中文区(贴合中文课题)，评测英文数据集时可用 wt-wt 全球区
                for r in ddgs.text(query, region=SEARCH_REGION, max_results=max_results):
                    results.append({
                        "title": r.get("title", ""),
                        "url": r.get("href") or r.get("url") or r.get("link", ""),
                        "snippet": r.get("body") or r.get("snippet", ""),
                    })
            if results:
                return results
            last_err = "空结果"                        # 空结果多为限流，退避后重试
        except Exception as e:
            last_err = e
        if attempt < SEARCH_RETRIES:
            time.sleep(1.5 * (attempt + 1) + random.random())  # 指数退避 + 抖动
    return [{"title": "检索失败", "url": "", "snippet": f"搜索出错：{last_err}"}]
