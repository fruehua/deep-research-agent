"""
深度研究 Agent 的 REST API（FastAPI）。
本地启动：uvicorn server:app --reload --port 8000
交互文档：http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent.research_graph import DeepResearchAgent

_state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("加载深度研究 Agent ...")
    _state["agent"] = DeepResearchAgent()
    print("就绪")
    yield
    _state.clear()


app = FastAPI(title="Deep Research Agent API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class ResearchRequest(BaseModel):
    topic: str


class ResearchResponse(BaseModel):
    topic: str
    report: str
    sources: list
    trajectory: list   # 返回 Agent 每一步做了什么，便于前端展示研究过程


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/research", response_model=ResearchResponse)
def research(req: ResearchRequest):
    if not req.topic.strip():
        raise HTTPException(status_code=400, detail="课题不能为空")
    result = _state["agent"].run(req.topic)
    return ResearchResponse(
        topic=req.topic,
        report=result.get("report", ""),
        sources=result.get("sources", []),
        trajectory=result.get("trajectory", []),
    )
