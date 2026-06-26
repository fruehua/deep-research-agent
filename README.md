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
| 📝 带引用报告 | Writer 强制"只用资料、每条结论标注 `[来源]`"，缓解幻觉、可核验 |
| 🧑‍🤝‍🧑 多角色协作 | 规划/检索/反思/撰写 四角色节点协作（multi-agent 风格） |
| 🛡️ 护栏 | `MAX_ITERATIONS` 限制循环轮数，防止无限循环烧 token |
| 👀 可观测 | 记录 trajectory（每一步做了什么），API 可返回研究过程 |
| 📊 质量评测 | 引用覆盖率 / 来源利用率（客观）+ 忠实度 / 全面性（LLM 裁判） |
| 🌐 REST API | FastAPI + 自动文档（`/docs`） |
| 🐳 容器化 | Dockerfile + docker-compose 一键部署 |

---

## 🧱 技术栈

LangGraph（带循环的状态图）· DeepSeek · DuckDuckGo 检索 · FastAPI · Docker

---

## 🏗️ Agent 循环

```
        规划(Planner)
            │
            ▼
        检索(Researcher) ◄────────┐
            │                     │ 资料不足，补子问题
            ▼                     │
        反思(Reflector) ──────────┘
            │ 资料足够 / 达到轮数上限
            ▼
        撰写(Writer) → 带引用的报告
```

这条"反思→续查"的回边，就是它区别于一次性问答流程的关键：**模型自己判断"够不够"，决定要不要再查一轮**。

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
├── agent/
│   ├── research_graph.py    # ★ LangGraph 研究循环（核心）
│   └── prompts.py           # 规划/反思/撰写 提示词
├── tools/
│   └── web_search.py        # 联网检索工具
└── evaluation/
    └── eval_report.py       # 报告质量评测
```

---

## 🗺️ Roadmap

- [ ] 检索结果去重与正文抓取（不止用 snippet）
- [ ] 流式返回研究过程（SSE）
- [ ] 接入 LangSmith 可观测
- [ ] 报告导出 Markdown / PDF

---

## 📝 许可

本项目用于学习与研究，欢迎参考与交流。
