"""命令行入口：python main.py "你的研究课题" """
import sys
from agent.research_graph import DeepResearchAgent

if __name__ == "__main__":
    topic = " ".join(sys.argv[1:]) or "对比国内三大云厂商的大模型 API 价格与能力"
    print(f"研究课题：{topic}\n")
    agent = DeepResearchAgent()
    result = agent.run(topic)
    print("\n===== 研究报告 =====\n")
    print(result["report"])
    print("\n===== 参考来源 =====")
    for s in result["sources"]:
        print(f"[{s['id']}] {s['title']} - {s['url']}")
