# Deep Research Agent — 深度研究智能体 🔎🤖

基于 **LangGraph + DeepSeek** 构建的深度研究 Agent：给一个课题，它自动**规划子问题 → 联网检索 → 反思补查 → 综合成一份带引用的研究报告**。核心是一个真正的多步 **Agent 循环**（规划-检索-反思-续查），并带有护栏、可观测与质量评测。

> **项目定位**：聚焦 **Agent 多步规划与循环（loop engineering）** 的学习与作品集项目，演示"自主研究"这一 2025–2026 热门 Agent 形态（Deep Research）。代码精简、可读、一条命令可运行。

---

## ✨ 功能特性

| 功能 | 说明 |
|---|---|
| 🧭 多步规划 | Planner 把课题拆解为可检索的子问题 |
| 🔁 反思-续查循环 | Reflector 判断资料是否充分，不足则补子问题**回到检索**，形成真正的 Agent 循环 |
| 🌐 联网检索 | 免费 DuckDuckGo 检索（无需 key），可平滑替换 Tavily |
| ⚡ 并行检索 | 线程池并发跑多个子问题检索，按 URL 全局去重，缩短总时延、去冗余 |
| 🧑‍🤝‍🧑 Orchestrator-Worker | 主管拆解课题 → 多个**子研究员(worker)并行**各自检索并产出小结 → 主管汇总，对齐 Anthropic 多智能体研究架构 |
| 🔌 MCP 封装 | 检索工具封装为标准 **MCP（Model Context Protocol）Server**（`mcp_server.py`, FastMCP），Claude Desktop / Cursor 等客户端即插即用 |
| 📝 带引用报告 | Writer 强制"只用资料、每条结论标注 `[来源]`"，缓解幻觉、可核验 |
| 🛡️ 护栏 | `MAX_ITERATIONS` 限制循环轮数，防止无限循环烧 token |
| 👀 可观测 | 记录 trajectory（每一步做了什么），API 可返回研究过程 |
| 📊 质量评测 | 引用覆盖率 / 来源利用率（客观）+ 忠实度 / 全面性（LLM 裁判） |
| 🌐 REST API | FastAPI + 自动文档（`/docs`） |
| 🐳 容器化 | Dockerfile + docker-compose 一键部署 |

---

## 🧱 技术栈

LangGraph（带循环的状态图）· DeepSeek · **Orchestrator-Worker 多智能体** · **MCP（Model Context Protocol）** · 线程池并行检索 · DuckDuckGo · FastAPI · Docker

---

## 🏗️ Agent 循环

```
        主管·规划(Orchestrator/Planner)
            │  拆解 & 分派子问题
            ▼
   ┌─ 子研究员1 ─┐
   ├─ 子研究员2 ─┤  并行检索+各自小结(ThreadPool) ◄────────┐
   └─ 子研究员N ─┘                                          │ 资料不足，补子问题
            │  按 URL 去重汇聚                                │
            ▼                                               │
        反思(Reflector) ───────────────────────────────────┘
            │ 资料足够 / 达到轮数上限
            ▼
        主管·汇总(Writer) → 综合各子研究员小结，产出带引用的报告
```

两个关键设计：
1. **反思→续查的回边**：模型自己判断"够不够"，决定要不要再查一轮 —— 区别于一次性问答的 Agent 循环。
2. **Orchestrator-Worker**：主管把课题拆给多个子研究员**并行**调研、各自先出小结，主管再汇总 —— 契合 Anthropic《Building a multi-agent research system》的主流多智能体范式。

---

## 🚀 快速开始

```bash
cd deep_research_agent
pip install -r requirements.txt
cp .env.example .env          # 填入 DEEPSEEK_API_KEY

# 命令行直接跑
python main.py "对比国内三大云厂商的大模型 API 价格与能力"

# 或起 API
uvicorn server:app --reload --port 8000   # 文档 http://127.0.0.1:8000/docs
```

Docker 一键部署：

```bash
cp .env.example .env
docker compose up --build
```

---

## 🌐 API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 健康检查 |
| POST | `/research` | body：`{"topic": "..."}`，返回 `report / sources / trajectory` |

```bash
curl -X POST http://127.0.0.1:8000/research \
  -H "Content-Type: application/json" \
  -d '{"topic": "RAG 检索优化有哪些手段"}'
```

---

## 📊 评测

```bash
python evaluation/eval_report.py
```

输出四项指标并保存 `eval_report_results.json`：
- **引用覆盖率 / 来源利用率**：不依赖模型的客观指标（可核验性）
- **忠实度 / 全面性**：LLM-as-judge（存在自评偏见等局限，与客观指标交叉印证）

---

## 📁 项目结构

```
deep_research_agent/
├── main.py                  # 命令行入口
├── server.py                # FastAPI 接口
├── config.py                # 环境变量 + 护栏参数
├── requirements.txt
├── Dockerfile / docker-compose.yml
├── mcp_server.py            # ★ 检索工具的 MCP Server（FastMCP，含 Windows pywin32 修复）
├── agent/
│   ├── research_graph.py    # ★ LangGraph 研究循环 + orchestrator-worker 并行（核心）
│   └── prompts.py           # 规划/子研究员/反思/汇总 提示词
├── tools/
│   └── web_search.py        # 联网检索工具
└── evaluation/
    └── eval_report.py       # 报告质量评测
```

### 🔌 作为 MCP Server 使用

```bash
python mcp_server.py          # 以 stdio 传输启动，供 MCP 客户端拉起
```

在 Claude Desktop / Cursor 等客户端注册：`command="python"`, `args=["mcp_server.py"]`，
即可调用其中的 `search` 工具。检索能力与 Agent 解耦，任何支持 MCP 的客户端都能复用。

---

## 🗺️ Roadmap

- [ ] 检索结果去重与正文抓取（不止用 snippet）
- [ ] 流式返回研究过程（SSE）
- [ ] 接入 LangSmith 可观测
- [ ] 报告导出 Markdown / PDF

---

## 📝 许可

本项目用于学习与研究，欢迎参考与交流。
