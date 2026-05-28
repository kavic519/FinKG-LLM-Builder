# 金融投资事件知识图谱与大模型应用

本项目基于 `data/SmoothNLP_investment_events_sample_2k.xlsx` 构建金融投资事件知识图谱，包含数据清洗、DeepSeek 信息抽取、Neo4j 导入和网页展示。

## 项目结构

- `scripts/process_data.py`：读取 Excel，清洗金额/日期/投资方，生成 `outputs/processed_events.json`。
- `scripts/import_neo4j.py`：将处理后的事件导入 Neo4j。
- `app/main.py`：FastAPI 后端，提供统计、搜索、详情和图谱接口。
- `web/`：网页仪表盘，展示统计图、图谱和模型抽取结果。
- `tests/`：数据处理测试。

## 环境配置

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env.local
```

在 `.env.local` 中配置：

```text
DEEPSEEK_API_KEY=你的 DeepSeek API Key
DEEPSEEK_MODEL=deepseek-v4-pro
DEEPSEEK_BASE_URL=https://api.deepseek.com

NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=你的 Neo4j 密码
```

## 生成处理结果

不调用大模型，直接使用结构化字段生成稳定结果：

```powershell
python scripts/process_data.py
```

调用 DeepSeek 抽取前 30 条样例：

```powershell
python scripts/process_data.py --use-llm --llm-limit 30 --llm-concurrency 5
```

确认费用和速率限制后，可对全部 2000 条调用：

```powershell
python scripts/process_data.py --use-llm --llm-concurrency 5
```

## 导入 Neo4j

先启动 Neo4j，再执行：

```powershell
python scripts/import_neo4j.py
```

图谱实体包括 `Company`、`Investor`、`FinancingEvent`、`Round`，关系包括 `PARTICIPATED_IN`、`FINANCED_COMPANY`、`HAS_ROUND`、`INVESTED_IN`。

## 启动网页

推荐一键启动。脚本会自动启动 Neo4j，检查是否已经导入数据，如果 Neo4j 里没有 `FinancingEvent` 节点，会自动执行导入，然后启动网页：

```powershell
.\start.ps1
```

等价命令：

```powershell
python scripts/start_project.py
```

如果只想用 JSON 模式启动网页，不启动 Neo4j：

```powershell
python scripts/start_project.py --skip-neo4j
```

如果 Neo4j 不在系统 PATH 中，在 `.env.local` 增加：

```text
NEO4J_BIN=E:\Program Files\neo4j-community-2026.04.0\bin\neo4j.ps1
```

也可以手动启动网页：

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

浏览器打开：

```text
http://127.0.0.1:8000
```

即使未连接 Neo4j，网页也会使用 `outputs/processed_events.json` 展示完整实验结果。

## API

- `GET /api/overview`
- `GET /api/search?q=红杉资本`
- `GET /api/graph?q=红杉资本`
- `GET /api/company/{name}`
- `GET /api/investor/{name}`
- `GET /api/event/{event_id}`

## 测试

```powershell
pytest
```
