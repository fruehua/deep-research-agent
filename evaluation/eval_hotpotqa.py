"""
用权威多跳问答基准 **HotpotQA** 评测本项目的“答案正确率（结果质量）”。

为什么选 HotpotQA：多跳（multi-hop）问答的事实标准基准（EMNLP 2018），
每题需跨多个文档、多步检索推理才能答对 —— 正好考验本项目
“规划 → 并行检索 → 反思 → 续查”循环与 orchestrator-worker 多研究员。
它与 evaluation/eval_report.py（引用覆盖率/忠实度，衡量“过程质量”）互补，
补上“结果质量”这一维度。

指标：
  - EM（Exact Match）：LLM 从报告中抽出的简短答案，与标准答案归一化后是否完全一致
  - F1：抽出答案与标准答案的 token 级 F1（HotpotQA 官方口径）
  - hit_rate：标准答案是否直接出现在报告文本里（不依赖任何模型的客观兜底指标）

用法：
    python evaluation/eval_hotpotqa.py            # 默认抽样 10 题
    python evaluation/eval_hotpotqa.py 20         # 抽样 20 题
数据集免费公开（HuggingFace: hotpot_qa），首次运行会联网下载少量样本。
"""
import sys, os, re, json, string, collections

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.research_graph import DeepResearchAgent
from config import DEEPSEEK_API_KEY, DEEPSEEK_MODEL, DEEPSEEK_BASE_URL
from langchain_deepseek import ChatDeepSeek

SAMPLE = int(sys.argv[1]) if len(sys.argv) > 1 else 10

EXTRACT_PROMPT = """Below is a research report generated for a question. Extract the **short answer**
to the question from the report (usually an entity name, a number, a date, or yes/no).

Rules:
- Answer in **English**, matching the language of the question and gold answers.
- For yes/no questions, answer exactly "yes" or "no".
- Return ONLY the short answer itself, no explanation, no quotes.

Question: {question}

Report:
{report}

Short answer:"""


# ---------- HotpotQA 官方归一化 & 打分 ----------
def normalize_answer(s):
    s = s.lower()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def em_score(pred, gold):
    return int(normalize_answer(pred) == normalize_answer(gold))


def f1_score(pred, gold):
    pt, gt = normalize_answer(pred).split(), normalize_answer(gold).split()
    if not pt or not gt:
        return 0.0
    common = collections.Counter(pt) & collections.Counter(gt)
    same = sum(common.values())
    if same == 0:
        return 0.0
    p, r = same / len(pt), same / len(gt)
    return 2 * p * r / (p + r)


LOCAL_PARQUET = os.getenv(
    "HOTPOT_PARQUET",
    os.path.join(os.path.dirname(__file__), "hotpotqa_validation.parquet"),
)
# HotpotQA fullwiki 验证集 parquet 直链（国内走镜像更稳）
_PARQUET_URL = ("https://hf-mirror.com/datasets/hotpot_qa/resolve/main/"
                "fullwiki/validation-00000-of-00001.parquet")


def load_samples(n):
    """从 HotpotQA 验证集(fullwiki 开放域)取前 n 条，只需 question+answer。

    优先读本地 parquet(无网络依赖)；缺失时自动从镜像下载一次并缓存。
    可用环境变量 HOTPOT_PARQUET 指向已有的 parquet 文件。"""
    import pandas as pd
    if not os.path.exists(LOCAL_PARQUET):
        import urllib.request
        print(f"本地无数据集，从镜像下载：{_PARQUET_URL}")
        urllib.request.urlretrieve(_PARQUET_URL, LOCAL_PARQUET)
    df = pd.read_parquet(LOCAL_PARQUET, columns=["question", "answer"]).head(n)
    return [{"question": r["question"], "answer": r["answer"]}
            for _, r in df.iterrows()]


RESULTS_PATH = "eval_hotpotqa_results.json"


def _summarize(rows):
    n = len(rows) or 1
    return {
        "samples": len(rows),
        "EM": round(sum(r["em"] for r in rows) / n, 3),
        "F1": round(sum(r["f1"] for r in rows) / n, 3),
        "hit_rate": round(sum(r["hit"] for r in rows) / n, 3),
    }


def _save(rows):
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "average": _summarize(rows)}, f,
                  ensure_ascii=False, indent=2)


def main():
    import time, random
    samples = load_samples(SAMPLE)
    print(f"已加载 HotpotQA 样本 {len(samples)} 条", flush=True)

    # 断点续跑：已评过的问题直接跳过，中途崩了/断网可接着跑
    rows, done = [], set()
    if os.path.exists(RESULTS_PATH):
        try:
            rows = json.load(open(RESULTS_PATH, encoding="utf-8")).get("rows", [])
            done = {r["question"] for r in rows}
            print(f"发现已有结果 {len(rows)} 条，续跑剩余部分", flush=True)
        except Exception:
            rows, done = [], set()

    agent = DeepResearchAgent()
    extractor = ChatDeepSeek(model=DEEPSEEK_MODEL, api_key=DEEPSEEK_API_KEY,
                             base_url=DEEPSEEK_BASE_URL, temperature=0)
    for i, s in enumerate(samples, 1):
        q, gold = s["question"], s["answer"]
        if q in done:
            continue
        print(f">>> [{i}/{len(samples)}] {q}", flush=True)
        try:
            res = agent.run(q)
            report = res.get("report", "")
            pred = extractor.invoke(
                EXTRACT_PROMPT.format(question=q, report=report)
            ).content.strip()
        except Exception as e:
            report, pred = "", f"[运行出错] {e}"
        em = em_score(pred, gold)
        f1 = round(f1_score(pred, gold), 3)
        hit = int(normalize_answer(gold) in normalize_answer(report))
        rows.append({"question": q, "gold": gold, "pred": pred,
                     "em": em, "f1": f1, "hit": hit,
                     "report_head": report[:300]})
        _save(rows)                                   # 每题落盘，保证可续跑
        print(f"    标准答案={gold} | 抽取={pred} | EM={em} F1={f1} 命中={hit}", flush=True)
        time.sleep(1 + 2 * random.random())            # 题间随机延时，缓解 DDG 限流

    print("\n===== HotpotQA 平均指标 =====", flush=True)
    print(_summarize(rows), flush=True)
    print(f"明细已保存到 {RESULTS_PATH}", flush=True)


if __name__ == "__main__":
    main()
