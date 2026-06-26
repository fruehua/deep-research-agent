import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from typing import TypedDict, List, Dict, Any
from langchain_deepseek import ChatDeepSeek
from langgraph.graph import StateGraph, END

from config import DEEPSEEK_API_KEY, DEEPSEEK_MODEL, DEEPSEEK_BASE_URL, MAX_ITERATIONS
from tools.web_search import web_search
from agent.prompts import PLANNER_PROMPT, REFLECT_PROMPT, WRITER_PROMPT


class ResearchState(TypedDict):
    topic: str            # 研究课题
    plan: List[str]       # 待检索的子问题队列（空=该去写报告了）
    gathered: List[Dict]  # 已收集资料 [{'sub_q','title','url','snippet'}]
    iterations: int       # 已反思-续查的轮数（配合 MAX_ITERATIONS 防跑飞）
    trajectory: List[str] # 可观测：记录 Agent 每一步做了什么
    report: str           # 最终报告
    sources: List[Dict]   # 参考来源


class DeepResearchAgent:
    """规划→检索→反思→(续查循环)→撰写 的深度研究 Agent"""

    def __init__(self):
        self.llm = ChatDeepSeek(model=DEEPSEEK_MODEL, api_key=DEEPSEEK_API_KEY,
                                base_url=DEEPSEEK_BASE_URL, temperature=0.3)
        self.graph = self._build_graph()

    @staticmethod
    def _parse_lines(text):
        out = []
        for line in text.splitlines():
            s = line.strip().lstrip("-*·0123456789. ").strip()
            if s and "FINISH" not in s:
                out.append(s)
        return out

    # ---------- 角色节点 ----------
    def planner_node(self, state: ResearchState) -> Dict[str, Any]:
        text = self.llm.invoke(PLANNER_PROMPT.format(topic=state["topic"])).content
        subqs = self._parse_lines(text)
        log = f"[规划] 拆出 {len(subqs)} 个子问题"
        print(log)
        return {"plan": subqs, "gathered": [], "iterations": 0,
                "trajectory": [log]}

    def researcher_node(self, state: ResearchState) -> Dict[str, Any]:
        new, logs = [], []
        for sub_q in state["plan"]:
            print(f"[检索] {sub_q}")
            logs.append(f"[检索] {sub_q}")
            for r in web_search(sub_q):
                new.append({"sub_q": sub_q, **r})
        return {"gathered": state["gathered"] + new, "plan": [],
                "trajectory": state["trajectory"] + logs}

    def reflector_node(self, state: ResearchState) -> Dict[str, Any]:
        findings = "\n".join(f"- {g['sub_q']}: {g['snippet'][:120]}" for g in state["gathered"])
        text = self.llm.invoke(
            REFLECT_PROMPT.format(topic=state["topic"], findings=findings)
        ).content.strip()
        iterations = state["iterations"] + 1

        if "FINISH" in text or iterations >= MAX_ITERATIONS:
            log = f"[反思] 资料足够或达到轮数上限，进入撰写（第 {iterations} 轮）"
            print(log)
            return {"plan": [], "iterations": iterations,
                    "trajectory": state["trajectory"] + [log]}

        _DROP = ("补充子问题", "如下", "无法支撑", "严重不相关", "资料摘要", "缺口", "以下")
        new_qs = [q for q in self._parse_lines(text)
                  if not q.endswith("：") and not q.endswith(":")
                  and not any(w in q for w in _DROP)]
        log = f"[反思] 仍有缺口，补 {len(new_qs)} 个子问题继续检索（第 {iterations} 轮）"
        print(log)
        return {"plan": new_qs, "iterations": iterations,
                "trajectory": state["trajectory"] + [log]}

    def writer_node(self, state: ResearchState) -> Dict[str, Any]:
        sources, lines = [], []
        for i, g in enumerate(state["gathered"], 1):
            sources.append({"id": i, "title": g["title"], "url": g["url"]})
            lines.append(f"[{i}] {g['title']} | 来源: {g['url']}\n{g['snippet']}")
        sources_block = "\n\n".join(lines)
        report = self.llm.invoke(
            WRITER_PROMPT.format(topic=state["topic"], sources_block=sources_block)
        ).content
        return {"report": report, "sources": sources,
                "trajectory": state["trajectory"] + ["[撰写] 报告生成完成"]}

    def _route_after_reflect(self, state: ResearchState) -> str:
        return "researcher" if state["plan"] else "writer"

    def _build_graph(self):
        g = StateGraph(ResearchState)
        g.add_node("planner", self.planner_node)
        g.add_node("researcher", self.researcher_node)
        g.add_node("reflector", self.reflector_node)
        g.add_node("writer", self.writer_node)
        g.set_entry_point("planner")
        g.add_edge("planner", "researcher")
        g.add_edge("researcher", "reflector")
        g.add_conditional_edges("reflector", self._route_after_reflect,
                                {"researcher": "researcher", "writer": "writer"})
        g.add_edge("writer", END)
        return g.compile()

    def run(self, topic: str) -> Dict[str, Any]:
        init = {"topic": topic, "plan": [], "gathered": [], "iterations": 0,
                "trajectory": [], "report": "", "sources": []}
        return self.graph.invoke(init)
