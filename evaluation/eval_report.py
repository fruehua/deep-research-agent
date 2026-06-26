"""
深度研究 Agent 的报告质量评测。

四个指标：
  - citation_coverage   引用覆盖率：有多少结论句带了 [来源] 标注（量化“可核验性/防幻觉”）
  - source_utilization  来源利用率：提供的资料里有多少被真正引用
  - faithfulness        忠实度（LLM 裁判，1-5）：报告是否都能在资料中找到依据
  - comprehensiveness   全面性（LLM 裁判，1-5）：是否覆盖了课题关键方面

说明：faithfulness/comprehensiveness 用 DeepSeek 当裁判（LLM-as-judge），
存在自评偏见等局限；引用覆盖率/来源利用率是不依赖模型的客观指标，可交叉印证。
"""
import sys, os, re, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.research_graph import DeepResearchAgent
from config import DEEPSEEK_API_KEY, DEEPSEEK_MODEL, DEEPSEEK_BASE_URL
from langchain_deepseek import ChatDeepSeek

TOPICS = [
    "对比国内主流大模型 API（DeepSeek、通义千问、文心）的能力与价格",
    "RAG 系统中常见的检索优化手段有哪些",
]

JUDGE_PROMPT = """你是研究报告质量评审。给定课题、可用资料、以及生成的报告，请打分。
课题：{topic}

可用资料（编号+标题）：
{sources}

报告：
{report}

请只返回 JSON，从两个维度打分（1-5 分）：
{{"faithfulness": 分数, "comprehensiveness": 分数, "comment": "一句话点评"}}
- faithfulness 忠实度：报告内容是否都能在资料中找到依据、有无编造
- comprehensiveness 全面性：是否较好覆盖了课题的关键方面"""


def citation_coverage(report):
    sentences = [s for s in re.split(r"[。\n]", report) if len(s.strip()) > 8]
    if not sentences:
        return 0.0
    cited = [s for s in sentences if re.search(r"\[\d+\]", s)]
    return round(len(cited) / len(sentences), 3)


def source_utilization(report, sources):
    if not sources:
        return 0.0
    used = set(int(n) for n in re.findall(r"\[(\d+)\]", report))
    return round(len(used) / len(sources), 3)


def main():
    agent = DeepResearchAgent()
    judge = ChatDeepSeek(model=DEEPSEEK_MODEL, api_key=DEEPSEEK_API_KEY,
                         base_url=DEEPSEEK_BASE_URL, temperature=0)
    rows = []
    for topic in TOPICS:
        print(f"\n>>> 研究：{topic}")
        res = agent.run(topic)
        report, sources = res["report"], res["sources"]
        cc = citation_coverage(report)
        su = source_utilization(report, sources)
        src_text = "\n".join(f"[{s['id']}] {s['title']}" for s in sources)
        raw = judge.invoke(JUDGE_PROMPT.format(topic=topic, sources=src_text, report=report)).content
        try:
            j = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
        except Exception:
            j = {"faithfulness": 0, "comprehensiveness": 0, "comment": "解析失败"}
        row = {"topic": topic, "citation_coverage": cc, "source_utilization": su, **j}
        rows.append(row)
        print(f"  引用覆盖率={cc} 来源利用率={su} 忠实度={j.get('faithfulness')} 全面性={j.get('comprehensiveness')}")

    n = len(rows) or 1
    avg = {
        "citation_coverage": round(sum(r["citation_coverage"] for r in rows) / n, 3),
        "source_utilization": round(sum(r["source_utilization"] for r in rows) / n, 3),
        "faithfulness": round(sum(r.get("faithfulness", 0) for r in rows) / n, 2),
        "comprehensiveness": round(sum(r.get("comprehensiveness", 0) for r in rows) / n, 2),
    }
    with open("eval_report_results.json", "w", encoding="utf-8") as f:
        json.dump({"rows": rows, "average": avg}, f, ensure_ascii=False, indent=2)
    print("\n===== 平均指标 =====")
    print(avg)
    print("明细已保存到 eval_report_results.json")


if __name__ == "__main__":
    main()
