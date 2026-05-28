# 金融投资事件知识图谱系统使用方法

本文档说明如何配置环境、生成数据、导入 Neo4j、启动网页，以及如何使用前端页面查看金融投资事件知识图谱。

## 1. 环境准备

在项目根目录打开 PowerShell：

```powershell
cd E:\AJK2303\JinRong\大作业\TeamWorkTo
```

创建并激活虚拟环境：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

安装依赖：

```powershell
pip install -r requirements.txt
```

复制环境配置文件：

```powershell
Copy-Item .env.example .env.local
```

在 `.env.local` 中配置 DeepSeek 和 Neo4j：

```text
DEEPSEEK_API_KEY=你的 DeepSeek API Key
DEEPSEEK_MODEL=deepseek-v4-pro
DEEPSEEK_BASE_URL=https://api.deepseek.com

NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=你的 Neo4j 密码
```

如果 Neo4j 命令不在系统 PATH 中，可以额外配置：

```text
NEO4J_BIN=E:\Program Files\neo4j-community-2026.04.0\bin\neo4j.ps1
```

## 2. 生成处理数据

项目原始数据位于：

```text
data/SmoothNLP_investment_events_sample_2k.xlsx
```

不调用大模型，直接使用表格字段生成稳定处理结果：

```powershell
python scripts/process_data.py
```

生成后会得到：

```text
outputs/processed_events.json
outputs/graph_export.json
```

如需调用 DeepSeek 抽取少量样例：

```powershell
python scripts/process_data.py --use-llm --llm-limit 30 --llm-concurrency 5
```

如需对全部 2000 条数据调用大模型，请确认费用和速率限制后执行：

```powershell
python scripts/process_data.py --use-llm --llm-concurrency 100
```

## 3. 导入 Neo4j

先确保 Neo4j 已启动，然后执行：

```powershell
python scripts/import_neo4j.py
```

导入后的图谱包含以下节点类型：

- `Company`：融资企业
- `Investor`：投资方
- `FinancingEvent`：融资事件
- `Round`：融资轮次

主要关系包括：

- `PARTICIPATED_IN`：投资方参与融资事件
- `FINANCED_COMPANY`：融资事件对应融资企业
- `HAS_ROUND`：融资事件所属融资轮次
- `INVESTED_IN`：投资方投资于企业

## 4. 启动系统

推荐使用一键启动脚本：

```powershell
.\start.ps1
```

等价命令：

```powershell
python scripts/start_project.py
```

启动脚本会尝试启动 Neo4j，并检查数据是否已经导入。如果 Neo4j 中没有 `FinancingEvent` 节点，会自动执行导入。

如果只想使用 JSON 数据模式，不启动 Neo4j：

```powershell
python scripts/start_project.py --skip-neo4j
```

也可以手动启动 FastAPI 服务：

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

浏览器访问：

```text
http://127.0.0.1:8000
```

## 5. 网页使用说明

### 5.1 查看统计概览

页面顶部展示核心统计指标：

- 融资事件数量
- 融资企业数量
- 投资方数量
- 融资轮次数量
- 金额披露数量

统计分析区域展示融资轮次分布、年度融资趋势、币种与披露情况。

### 5.2 搜索企业或投资方

在左侧搜索框输入企业名或投资方名称，例如：

```text
红杉资本
腾讯投资
邦盛科技
```

点击搜索按钮后，中间图谱会显示相关子图，右侧详情面板会展示匹配事件信息。

### 5.3 使用 Nodes 类型筛选

左侧 `Nodes` 区域可以按节点类型查看节点列表：

- `*`：全部节点
- `融资企业`：只查看企业节点
- `投资方`：只查看投资机构节点
- `融资事件`：只查看融资事件节点
- `融资轮次`：只查看轮次节点

节点列表采用分页加载。默认先显示 120 条，点击 `加载更多` 可以继续追加。

点击企业、投资方或轮次节点时，系统会自动搜索并刷新图谱。

点击融资事件节点，例如 `EVT-0001`，系统会展示该事件相关的知识图谱，包括融资企业、投资方和融资轮次。

### 5.4 图谱区域操作

中间图谱区域展示当前搜索结果的知识图谱。

可用操作：

- 拖动画布：移动图谱视图
- 滚轮缩放：放大或缩小图谱
- 点击节点：查看当前节点或事件详情
- `全图样例`：显示一组全图样例数据
- `重置视图`：重新适配当前图谱位置

### 5.5 查看事件详情

右侧详情面板展示当前选中事件的信息，包括：

- 事件编号和企业名称
- 投资方
- 融资时间、轮次、金额
- 抽取来源和置信度
- 事件原文
- 大模型抽取 JSON

## 6. API 接口

系统主要接口如下：

```text
GET /api/health
GET /api/overview
GET /api/search?q=红杉资本
GET /api/graph?q=红杉资本
GET /api/nodes/summary
GET /api/nodes?node_type=Investor&offset=0&limit=120
GET /api/company/{name}
GET /api/investor/{name}
GET /api/event/{event_id}
```

示例：

```text
http://127.0.0.1:8000/api/graph?q=EVT-0001
```

该接口会返回 `EVT-0001` 对应融资事件的子图数据。

## 7. 运行测试

执行测试：

```powershell
python -m pytest
```

当前测试主要覆盖数据读取、日期格式、金额解析和投资方拆分逻辑。

## 8. 常见问题

### 页面样式或交互没有更新

浏览器可能缓存了旧的 CSS 或 JS。可以按：

```text
Ctrl + F5
```

强制刷新页面。

### Neo4j 无法连接

检查 `.env.local` 中的配置：

```text
NEO4J_URI
NEO4J_USER
NEO4J_PASSWORD
NEO4J_BIN
```

如果暂时不使用 Neo4j，可以使用 JSON 模式启动：

```powershell
python scripts/start_project.py --skip-neo4j
```

### 点击 `*` 节点类型卡顿

当前版本已改为分页加载。每次只渲染一批节点，避免一次性加载全部 5421 个节点造成卡顿。

### 融资事件节点点击后不显示图谱

当前版本已支持按事件编号查询图谱，例如：

```text
EVT-0001
```

点击融资事件列表中的事件，会显示该事件关联的企业、投资方和轮次子图。

