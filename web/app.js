const api = {
  async get(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
    return response.json();
  },
};

const TYPE_LABELS = {
  Company: "融资企业",
  Investor: "投资方",
  FinancingEvent: "融资事件",
  Round: "融资轮次",
};

const RELATION_LABELS = {
  FINANCED_COMPANY: "融资对象",
  HAS_ROUND: "所属轮次",
  PARTICIPATED_IN: "参与投资",
};

const TYPE_COLORS = {
  Company: { background: "#dbeafe", border: "#2563eb", text: "#2563eb" },
  Investor: { background: "#ccfbf1", border: "#0f766e", text: "#0f766e" },
  FinancingEvent: { background: "#ffe4e6", border: "#be123c", text: "#be123c" },
  Round: { background: "#fef3c7", border: "#a16207", text: "#a16207" },
};

const CURRENCY_LABELS = {
  CNY: "人民币",
  USD: "美元",
  HKD: "港元",
  OTHER: "其他",
  UNDISCLOSED: "未披露",
};

let network = null;
let graphStore = { rawNodes: [], rawLinks: [], nodes: null, edges: null };
const NODE_PAGE_SIZE = 120;
let nodeBrowserState = { type: "Company", offset: 0, total: 0, requestId: 0 };
let nodeSummaryCache = null;

function pairList(data) {
  return data.map(([name, value]) => ({ name: CURRENCY_LABELS[name] || name, value }));
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setStatus(health) {
  const status = document.querySelector("#status");
  status.textContent = health.neo4j_available ? "Neo4j 已连接" : "JSON 数据模式";
}

function renderSummary(data) {
  const metrics = [
    ["融资事件", data.event_count],
    ["融资企业", data.company_count],
    ["投资方", data.investor_count],
    ["融资轮次", data.round_count],
    ["金额披露", data.amount_disclosed_count],
  ];
  document.querySelector("#summaryGrid").innerHTML = metrics
    .map(
      ([label, value]) => `
        <article class="metric">
          <p class="label">${label}</p>
          <p class="value">${value}</p>
        </article>
      `,
    )
    .join("");
}

function chartBase(id) {
  return echarts.init(document.querySelector(id));
}

function renderCharts(data) {
  const roundChart = chartBase("#roundChart");
  const rounds = pairList(data.round_distribution.slice(0, 12));
  roundChart.setOption({
    title: { text: "融资轮次分布", textStyle: { fontSize: 14 } },
    tooltip: {},
    grid: { left: 70, top: 40, right: 20, bottom: 24 },
    xAxis: { type: "value" },
    yAxis: { type: "category", data: rounds.map((item) => item.name).reverse() },
    series: [{ type: "bar", data: rounds.map((item) => item.value).reverse(), itemStyle: { color: "#2563eb" } }],
  });

  const yearChart = chartBase("#yearChart");
  yearChart.setOption({
    title: { text: "年度融资趋势", textStyle: { fontSize: 14 } },
    tooltip: { trigger: "axis" },
    grid: { left: 48, top: 40, right: 20, bottom: 32 },
    xAxis: { type: "category", data: data.year_distribution.map(([year]) => year) },
    yAxis: { type: "value" },
    series: [{ type: "line", smooth: true, data: data.year_distribution.map(([, value]) => value), color: "#0f766e" }],
  });

  const currencyChart = chartBase("#currencyChart");
  currencyChart.setOption({
    title: { text: "币种与披露情况", textStyle: { fontSize: 14 } },
    tooltip: { trigger: "item" },
    series: [
      {
        type: "pie",
        radius: ["42%", "70%"],
        data: pairList(data.currency_distribution),
        color: ["#94a3b8", "#2563eb", "#0f766e", "#a16207", "#be123c"],
      },
    ],
  });

  window.addEventListener("resize", () => {
    roundChart.resize();
    yearChart.resize();
    currencyChart.resize();
    if (network) network.fit({ animation: true });
  });
}

function graphNode(node) {
  const isEvent = node.type === "FinancingEvent";
  const color = TYPE_COLORS[node.type];
  return {
    id: node.id,
    label: node.label,
    title: `${TYPE_LABELS[node.type]}：${node.label}`,
    group: node.type,
    color,
    shape: isEvent ? "box" : "dot",
    size: node.type === "Investor" ? 18 : 16,
    margin: isEvent ? 8 : undefined,
    borderWidth: 2,
    shadow: { enabled: true, color: "rgba(15, 23, 42, 0.12)", size: 8, x: 0, y: 3 },
    font: {
      face: "Microsoft YaHei",
      size: isEvent ? 12 : 14,
      color: "#172033",
      vadjust: isEvent ? 0 : -2,
    },
  };
}

function graphEdge(link, index) {
  const label = RELATION_LABELS[link.label] || link.label;
  return {
    id: index,
    from: link.source,
    to: link.target,
    label,
    arrows: "to",
    font: { size: 11, align: "middle", color: "#475569", strokeWidth: 4, strokeColor: "#ffffff" },
    color: { color: "#94a3b8", highlight: "#2563eb", hover: "#2563eb" },
    width: 1.3,
    smooth: { type: "dynamic", roundness: 0.35 },
  };
}

function renderNodeDetail(nodeId) {
  const node = graphStore.rawNodes.find((item) => item.id === nodeId);
  if (!node) return;
  document.querySelector("#nodeDetail").innerHTML = `
    <div class="kv">
      <b>当前节点</b>
      <span class="badge ${node.type}">${TYPE_LABELS[node.type]}</span>
      <div class="item-title" style="margin-top:8px">${escapeHtml(node.label)}</div>
    </div>
  `;
}

async function renderGraph(query = "") {
  const data = await api.get(`/api/graph?q=${encodeURIComponent(query)}&limit=100`);
  graphStore.rawNodes = data.nodes;
  graphStore.rawLinks = data.links;
  document.querySelector("#graphMeta").textContent = `${data.nodes.length} 个节点 / ${data.links.length} 条关系`;

  const nodes = new vis.DataSet(data.nodes.map(graphNode));
  const edges = new vis.DataSet(data.links.map(graphEdge));
  graphStore.nodes = nodes;
  graphStore.edges = edges;

  network = new vis.Network(
    document.querySelector("#graph"),
    { nodes, edges },
    {
      layout: { improvedLayout: true },
      physics: {
        enabled: true,
        solver: "forceAtlas2Based",
        forceAtlas2Based: {
          gravitationalConstant: -105,
          centralGravity: 0.012,
          springLength: 155,
          springConstant: 0.08,
          damping: 0.42,
        },
        stabilization: { iterations: 180, fit: true },
      },
      interaction: {
        hover: true,
        tooltipDelay: 160,
        navigationButtons: true,
        keyboard: true,
      },
      nodes: { chosen: true },
      edges: { chosen: true },
    },
  );

  network.once("stabilizationIterationsDone", () => {
    network.setOptions({ physics: false });
    network.fit({ animation: { duration: 500, easingFunction: "easeInOutQuad" }, scale: 0.92 });
  });

  network.on("click", async (params) => {
    const [nodeId] = params.nodes;
    if (!nodeId) return;
    renderNodeDetail(nodeId);
    if (nodeId.startsWith("event:")) {
      await showEvent(nodeId.replace("event:", ""));
    }
  });
}

async function openEventGraph(eventId) {
  document.querySelector("#searchInput").value = eventId;
  document.querySelector("#graphMeta").textContent = "加载中";
  await renderGraph(eventId);
  await showEvent(eventId);
}

function restoreWindowScroll(position) {
  requestAnimationFrame(() => {
    window.scrollTo(position.x, position.y);
  });
}

function renderNodeLabels(summary, selectedType) {
  document.querySelector("#nodeLabels").innerHTML = `
    <button class="node-pill all ${selectedType === "All" ? "active" : ""}" type="button" data-type="All" title="${summary.total} 个节点">*</button>
    ${Object.entries(TYPE_LABELS)
      .map(([type, label]) => {
        const active = type === selectedType ? "active" : "";
        const count = summary.counts[type] ?? 0;
        return `<button class="node-pill ${type} ${active}" type="button" data-type="${type}" title="${count} 个节点">${label}</button>`;
      })
      .join("")}
  `;
  document.querySelectorAll(".node-pill").forEach((button) => {
    button.addEventListener("click", () => loadNodeBrowser(button.dataset.type));
  });
}

async function loadNodeBrowser(selectedType = "Company") {
  if (selectedType === nodeBrowserState.type && nodeBrowserState.offset > 0) return;
  nodeBrowserState.type = selectedType;
  nodeBrowserState.offset = 0;
  const summary = nodeSummaryCache || (nodeSummaryCache = await api.get("/api/nodes/summary"));
  if (nodeBrowserState.type !== selectedType) return;
  document.querySelector("#nodeSummaryTitle").textContent = `Nodes (${summary.total.toLocaleString("zh-CN")})`;
  renderNodeLabels(summary, selectedType);
  await renderNodeBrowser(selectedType, false);
}

function nodeEntryMarkup(node) {
  const meta = node.meta || `${node.count} 条相关事件`;
  return `
    <div class="node-entry" data-type="${node.type}" data-name="${escapeHtml(node.name)}" data-event="${node.event_id || ""}">
      <div class="node-entry-title">${escapeHtml(node.name)}</div>
      <div class="node-entry-meta">${TYPE_LABELS[node.type]} · ${escapeHtml(meta)}</div>
    </div>
  `;
}

function bindNodeEntries() {
  document.querySelectorAll(".node-entry").forEach((entry) => {
    if (entry.dataset.bound === "true") return;
    entry.dataset.bound = "true";
    entry.addEventListener("click", async () => {
      if (entry.dataset.event) {
        await openEventGraph(entry.dataset.event);
      } else {
        await search(entry.dataset.name);
      }
    });
  });
}

async function renderNodeBrowser(nodeType, append = false) {
  const browser = document.querySelector("#nodeBrowser");
  const scrollPosition = { x: window.scrollX, y: window.scrollY };
  const requestId = nodeBrowserState.requestId + 1;
  nodeBrowserState.requestId = requestId;
  const offset = append ? nodeBrowserState.offset : 0;
  if (!append) {
    browser.innerHTML = '<div class="node-loading">加载节点中...</div>';
    browser.scrollTop = 0;
    restoreWindowScroll(scrollPosition);
  } else {
    document.querySelector("#loadMoreNodes")?.setAttribute("disabled", "true");
  }

  const data = await api.get(
    `/api/nodes?node_type=${encodeURIComponent(nodeType)}&offset=${offset}&limit=${NODE_PAGE_SIZE}`,
  );
  if (requestId !== nodeBrowserState.requestId || nodeType !== nodeBrowserState.type) return;

  nodeBrowserState.offset = data.offset + data.nodes.length;
  nodeBrowserState.total = data.total;
  const entries = data.nodes.map(nodeEntryMarkup).join("");
  const hasMore = nodeBrowserState.offset < nodeBrowserState.total;
  const footer = `
    <div class="node-page-meta">已显示 ${nodeBrowserState.offset.toLocaleString("zh-CN")} / ${data.total.toLocaleString("zh-CN")} 个节点</div>
    ${
      hasMore
        ? '<button class="node-load-more" id="loadMoreNodes" type="button">加载更多</button>'
        : ""
    }
  `;

  if (append) {
    document.querySelector("#nodeBrowserFooter")?.remove();
    browser.insertAdjacentHTML("beforeend", entries);
    browser.insertAdjacentHTML("beforeend", `<div id="nodeBrowserFooter">${footer}</div>`);
  } else {
    browser.innerHTML = `${entries}<div id="nodeBrowserFooter">${footer}</div>`;
    browser.scrollTop = 0;
  }

  bindNodeEntries();
  document.querySelector("#loadMoreNodes")?.addEventListener("click", () => renderNodeBrowser(nodeType, true));
  restoreWindowScroll(scrollPosition);
}

function renderSearchResults(data) {
  const entities = [
    ...data.companies.map((item) => ({ ...item, kind: "Company", label: "融资企业" })),
    ...data.investors.map((item) => ({ ...item, kind: "Investor", label: "投资方" })),
  ];
  document.querySelector("#entityResults").innerHTML = `
    <div class="list">
      ${entities
        .map(
          (item) => `
          <div class="item entity-item" data-name="${escapeHtml(item.name)}">
            <div class="item-title">${escapeHtml(item.name)}</div>
            <div class="item-meta">${item.label} · ${item.count} 条相关事件</div>
          </div>
        `,
        )
        .join("") || '<div class="item-meta">没有匹配实体</div>'}
    </div>
  `;
  document.querySelector("#eventResults").innerHTML = `
    <div class="list">
      ${data.events
        .map(
          (event) => `
          <div class="item event-item" data-id="${event.event_id}">
            <div class="item-title">${event.event_id} · ${escapeHtml(event.company)}</div>
            <div class="item-meta">${event.financing_date} · ${escapeHtml(event.round)} · ${escapeHtml(event.amount_text)}</div>
          </div>
        `,
        )
        .join("") || '<div class="item-meta">没有匹配事件</div>'}
    </div>
  `;
  document.querySelectorAll(".event-item").forEach((item) => {
    item.addEventListener("click", async () => {
      await openEventGraph(item.dataset.id);
    });
  });
  document.querySelectorAll(".entity-item").forEach((item) => {
    item.addEventListener("click", () => search(item.dataset.name));
  });
}

async function showEvent(eventId) {
  const event = await api.get(`/api/event/${encodeURIComponent(eventId)}`);
  const provider = event.llm_extraction.provider === "deepseek" ? "DeepSeek" : "结构化字段";
  const status = event.llm_extraction.status === "ok" ? "成功" : "兜底";
  document.querySelector("#eventDetail").innerHTML = `
    <div class="detail">
      <div class="kv"><b>事件</b>${event.event_id} · ${escapeHtml(event.company)}</div>
      <div class="kv"><b>投资方</b>${event.investors.map(escapeHtml).join(" / ")}</div>
      <div class="kv"><b>融资信息</b>${event.financing_date} · ${escapeHtml(event.round)} · ${escapeHtml(event.amount_text)}</div>
      <div class="kv"><b>抽取来源</b>${provider} · ${status} · 置信度 ${event.llm_extraction.confidence}</div>
      <div class="kv"><b>事件原文</b>${escapeHtml(event.source_text)}</div>
      <div class="kv"><b>抽取结果 JSON</b><pre>${escapeHtml(JSON.stringify(event.llm_extraction, null, 2))}</pre></div>
    </div>
  `;
}

async function search(value) {
  const query = value || document.querySelector("#searchInput").value.trim();
  if (!query) return;
  document.querySelector("#searchInput").value = query;
  document.querySelector("#graphMeta").textContent = "加载中";
  const data = await api.get(`/api/search?q=${encodeURIComponent(query)}&limit=24`);
  renderSearchResults(data);
  await renderGraph(query);
  if (data.events.length) await showEvent(data.events[0].event_id);
}

async function boot() {
  const [health, overview] = await Promise.all([api.get("/api/health"), api.get("/api/overview")]);
  setStatus(health);
  renderSummary(overview);
  renderCharts(overview);
  await loadNodeBrowser("Company");
  await search(document.querySelector("#searchInput").value);

  document.querySelector("#searchButton").addEventListener("click", () => search());
  document.querySelector("#searchInput").addEventListener("keydown", (event) => {
    if (event.key === "Enter") search();
  });
  document.querySelectorAll(".chip").forEach((button) => {
    button.addEventListener("click", () => search(button.dataset.query));
  });
  document.querySelector("#fitGraphButton").addEventListener("click", () => {
    if (network) network.fit({ animation: true });
  });
  document.querySelector("#fullGraphButton").addEventListener("click", async () => {
    document.querySelector("#searchInput").value = "";
    await renderGraph("");
    document.querySelector("#entityResults").innerHTML = '<div class="item-meta">当前显示全图样例</div>';
    document.querySelector("#eventResults").innerHTML = '<div class="item-meta">点击图谱中的事件节点查看详情</div>';
  });
}

boot().catch((error) => {
  document.querySelector("#status").textContent = "加载失败";
  document.querySelector("#eventDetail").textContent = error.message;
});
