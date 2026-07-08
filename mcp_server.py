"""
把联网检索能力封装成标准 **MCP（Model Context Protocol）Server**。

MCP 是 Anthropic 提出、正在成为事实标准的“Agent ↔ 工具/数据源”互操作协议：
任何支持 MCP 的客户端（Claude Desktop、Cursor、以及本项目的 Agent）都能即插即用地
调用这里暴露的检索工具，无需和具体实现耦合。

本地自测（stdio）：
    python mcp_server.py
在 MCP 客户端里注册（stdio 方式）：
    command = "python"，args = ["mcp_server.py"]

Windows 提示：安装 mcp 后若报 pywin32 相关错误，需 `pip install pywin32`；
若依赖装在自定义目录（如 D 盘），其子目录 win32/pywin32_system32 需加入 sys.path。
"""
import sys, os

sys.path.insert(0, os.path.dirname(__file__))


def _ensure_pywin32_on_path():
    """Windows 修复：mcp 依赖 pywin32(pywintypes)。当依赖被 pip 装到自定义 --target
    目录(如 D 盘)时，pywin32 的 win32 / pywin32_system32 子目录不会自动进 sys.path，
    导致 `import pywintypes` 失败。这里遍历 sys.path 反查同级子目录补进来。"""
    if sys.platform != "win32":
        return
    try:
        import pywintypes  # noqa: F401
        return
    except ImportError:
        for p in list(sys.path):
            for sub in ("pywin32_system32", "win32", "win32/lib"):
                d = os.path.join(p, sub)
                if os.path.isdir(d) and d not in sys.path:
                    sys.path.append(d)


_ensure_pywin32_on_path()

from mcp.server.fastmcp import FastMCP
from tools.web_search import web_search
from config import RESULTS_PER_QUERY

mcp = FastMCP("deep-research-search")


@mcp.tool()
def search(query: str, max_results: int = RESULTS_PER_QUERY) -> list:
    """联网检索给定 query，返回 [{'title','url','snippet'}] 列表。

    Args:
        query: 要检索的问题或关键词
        max_results: 返回的结果条数上限
    """
    return web_search(query, max_results=max_results)


if __name__ == "__main__":
    # 默认以 stdio 传输运行，供 MCP 客户端作为子进程拉起
    mcp.run()
