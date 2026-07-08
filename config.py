import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# 护栏：反思-续查 循环的最大轮数，防止无限循环（loop engineering 的关键）
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "3"))
RESULTS_PER_QUERY = int(os.getenv("RESULTS_PER_QUERY", "3"))

# 检索地区：默认中文区(cn-zh)贴合中文课题；评测英文数据集时可设 wt-wt(全球区)
SEARCH_REGION = os.getenv("SEARCH_REGION", "cn-zh")
# 检索限流退避的重试次数（应对 DuckDuckGo 限流/偶发 TLS 失败）
SEARCH_RETRIES = int(os.getenv("SEARCH_RETRIES", "2"))

# orchestrator-worker：并行子研究员（worker）的最大并发数
# 一个 worker 负责一个子问题的“检索 + 小结”，线程池并发以缩短总时延
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "4"))

if not DEEPSEEK_API_KEY:
    raise RuntimeError("未设置 DEEPSEEK_API_KEY，请在 .env 文件中配置（可参考 .env.example）")
