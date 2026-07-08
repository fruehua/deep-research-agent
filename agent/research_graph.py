import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import TypedDict, List, Dict, Any
from langchain_deepseek import ChatDeepSeek
from langgraph.graph import StateGraph, END

from config import (DEEPSEEK_API_KEY, DEEPSEEK_MODEL, DEEPSEEK_BASE_URL,
                    MAX_ITERATIONS, MAX_WORKERS)
from tools.web_search import web_search
from agent.prompts import PLANNER_PROMPT, REFLECT_PROMPT, WORKER_PROMPT, WRITER_PROMPT


class ResearchState(TypedDict):
    topic: str            # 研究课题
    plan: List[str]       # 待检索的子问题队列（空=该去写报告了）
    gathered: List[Dict]  # 已收集资料 [{'sub_q','title','url','snippet'}]（按 URL 去重）
    notes: List[Dict]     # 各子研究员(worker)的初步小结 [{'sub_q','note'}]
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

    @staticmethod
    def _normalize(q: str) -> str:
        """归一化子问题文本用于去重比较：去空白、去常见标点、转小写。
        只能捕获逐字/近似重复，无法识别改写后的语义重复（已知局限）。"""
        import re
        return re.sub(r"[\s，。？！?!、,.]", "", q).lower()

    # ---------- 角色节点 ----------
    def planner_node(self, state: ResearchState) -> Dict[str, Any]:
        """主管(orchestrator)：把课题拆成子问题，分发给子研究员(worker)"""
        text = self.llm.invoke(PLANNER_PROMPT.format(topic=state["topic"])).content
        subqs = self._parse_lines(text)
        log = f"[规划] 主管拆出 {len(subqs)} 个子问题，将分派给子研究员"
        print(log)
        return {"plan": subqs, "gathered": [], "notes": [], "iterations": 0,
                "trajectory": [log]}

    def _worker(self, topic: str, sub_q: str) -> Dict[str, Any]:
        """单个子研究员(worker)：独立检索 + 产出带证据的小结。供线程池并发调用。"""
        results = web_search(sub_q)
        findings = "\n".join(f"- {r['title']}: {r['snippet'][:200]}" for r in results) or "（无有效检索结果）"
        note = self.llm.invoke(
            WORKER_PROMPT.format(topic=topic, sub_q=sub_q, findings=findings)
        ).content.strip()
        return {"sub_q": sub_q, "results": results, "note": note}

    def researcher_node(self, state: ResearchState) -> Dict[str, Any]:
        """orchestrator-worker：多个子研究员并行检索，主管按 URL 去重后汇聚资料与小结"""
        topic, plan = state["topic"], state["plan"]
        logs = [f"[分派] {len(plan)} 个子问题交给 {min(len(plan), MAX_WORKERS)} 路并行子研究员"]
        print(logs[0])

        outcomes: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            futures = {ex.submit(self._worker, topic, q): q for q in plan}
            for fut in as_completed(futures):
                outcomes.append(fut.result())

        # 按原始子问题顺序汇聚，保证结果稳定；按 URL 全局去重
        by_q = {o["sub_q"]: o for o in outcomes}
        seen = {g["url"] for g in state["gathered"] if g["url"]}
        new, notes = [], []
        for sub_q in plan:
            o = by_q.get(sub_q)
            if not o:
                continue
            notes.append({"sub_q": sub_q, "note": o["note"]})
            for r in o["results"]:
                if r["url"] and r["url"] in seen:
                    continue
                if r["url"]:
                    seen.add(r["url"])
                new.append({"sub_q": sub_q, **r})
            logs.append(f"[子研究员] {sub_q} → 收 {len(o['results'])} 条、已小结")
            print(logs[-1])

        return {"gathered": state["gathered"] + new,
                "notes": state["notes"] + notes, "plan": [],
                "trajectory": state["trajectory"] + logs}

    def reflector_node(self, state: ResearchState) -> Dict[str, Any]:
        findings = "\n".join(f"- {g['sub_q']}: {g['snippet'][:120]}" for g in state["gathered"])
        asked = [n["sub_q"] for n in state["notes"]]
        asked_block = "\n".join(f"- {q}" for q in asked) or "（无）"
        text = self.llm.invoke(
            REFLECT_PROMPT.format(topic=state["topic"], findings=findings,
                                  asked_questions=asked_block)
        ).content.strip()
        iterations = state["iterations"] + 1

        if "FINISH" in text or iterations >= MAX_ITERATIONS:
            log = f"[反思] 资料足够或达到轮数上限，进入撰写（第 {iterations} 轮）"
            print(log)
            return {"plan": [], "iterations": iterations,
                    "trajectory": state["trajectory"] + [log]}

        _DROP = ("补充子问题", "如下", "无法支撑", "严重不相关", "资料摘要", "缺口", "以下")
        candidates = [q for q in self._parse_lines(text)
                      if not q.endswith("：") and not q.endswith(":")
                      and not any(w in q for w in _DROP)]

        # 过滤掉与历史已问子问题逐字/近似重复的项，防止 Reflector 在同一个缺口上原地打转
        asked_norm = {self._normalize(q) for q in asked}
        new_qs = [q for q in candidates if self._normalize(q) not in asked_norm]
        dropped = len(candidates) - len(new_qs)

        log = f"[反思] 仍有缺口，补 {len(new_qs)} 个子问题继续检索（第 {iterations} 轮）"
        if dropped:
            log += f"，过滤掉 {dropped} 个与历史重复的子问题"
        print(log)
        # 若候选全被过滤（模型想不出新角度），视为该缺口已无法继续深挖，直接进入撰写
        return {"plan": new_qs, "iterations": iterations,
                "trajectory": state["trajectory"] + [log]}

    def writer_node(self, state: ResearchState) -> Dict[str, Any]:
        """主管(lead)汇总：综合各子研究员小结 + 带编号原始资料，写带引用报告"""
        sources, lines = [], []
        for i, g in enumerate(state["gathered"], 1):
            sources.append({"id": i, "title": g["title"], "url": g["url"]})
            lines.append(f"[{i}] {g['title']} | 来源: {g['url']}\n{g['snippet']}")
        sources_block = "\n\n".join(lines)
        worker_notes = "\n".join(f"- 【{n['sub_q']}】{n['note']}" for n in state["notes"]) or "（无）"
        report = self.llm.invoke(
            WRITER_PROMPT.format(topic=state["topic"], worker_notes=worker_notes,
                                 sources_block=sources_block)
        ).content
        return {"report": report, "sources": sources,
                "trajectory": state["trajectory"] + ["[汇总] 主管综合各子研究员小结，报告生成完成"]}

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
        init = {"topic": topic, "plan": [], "gathered": [], "notes": [],
                "iterations": 0, "trajectory": [], "report": "", "sources": []}
        return self.graph.invoke(init)
