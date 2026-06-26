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

if not DEEPSEEK_API_KEY:
    raise RuntimeError("未设置 DEEPSEEK_API_KEY，请在 .env 文件中配置（可参考 .env.example）")
