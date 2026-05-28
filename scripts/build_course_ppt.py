from __future__ import annotations

import shutil
from pathlib import Path

import win32com.client


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs" / "ppt"
ASSET_DIR = OUT_DIR / "assets"
PPTX_PATH = OUT_DIR / "金融投资事件知识图谱课程汇报.pptx"

GENERATED_BG = Path(
    r"C:\Users\KavicNoa\.codex\generated_images\019e6da8-d084-7211-92b2-00bc2274f486\ig_0d7f3bf5db9793f0016a182bfbea44819a88fae812ffbba411.png"
)
WEB_SCREENSHOT = ROOT / "屏幕截图 2026-05-28 193152.png"


W, H = 960, 540

COLORS = {
    "bg": 0xFBF7F5,
    "white": 0xFFFFFF,
    "ink": 0x332017,
    "muted": 0x897368,
    "line": 0xEFE3DC,
    "blue": 0xEB6325,
    "teal": 0x6E760F,
    "amber": 0x00B0F4,
    "coral": 0xCACAFE,
    "red": 0x3C12BE,
}


def rgb(hex_value: str) -> int:
    value = hex_value.lstrip("#")
    r, g, b = int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    return r + (g << 8) + (b << 16)


PALETTE = {
    "bg": rgb("#f5f7fb"),
    "white": rgb("#ffffff"),
    "ink": rgb("#172033"),
    "muted": rgb("#687389"),
    "line": rgb("#dce3ef"),
    "blue": rgb("#2563eb"),
    "teal": rgb("#0f766e"),
    "amber": rgb("#f4b000"),
    "coral": rgb("#fecaca"),
    "red": rgb("#be123c"),
}


def setup_assets() -> tuple[Path | None, Path | None]:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    bg_out = None
    if GENERATED_BG.exists():
        bg_out = ASSET_DIR / "imagegen-kg-background.png"
        shutil.copy2(GENERATED_BG, bg_out)
    screen_out = None
    if WEB_SCREENSHOT.exists():
        screen_out = ASSET_DIR / "web-dashboard-reference.png"
        shutil.copy2(WEB_SCREENSHOT, screen_out)
    return bg_out, screen_out


def set_text(shape, text: str, size=20, color=None, bold=False, align=1):
    shape.TextFrame.TextRange.Text = text
    tr = shape.TextFrame.TextRange
    tr.Font.Name = "Microsoft YaHei"
    tr.Font.Size = size
    tr.Font.Bold = -1 if bold else 0
    tr.Font.Color.RGB = color if color is not None else PALETTE["ink"]
    tr.ParagraphFormat.Alignment = align
    shape.TextFrame.MarginLeft = 8
    shape.TextFrame.MarginRight = 8
    shape.TextFrame.MarginTop = 4
    shape.TextFrame.MarginBottom = 4
    return shape


def add_text(slide, x, y, w, h, text, size=20, color=None, bold=False, align=1):
    box = slide.Shapes.AddTextbox(1, x, y, w, h)
    return set_text(box, text, size, color, bold, align)


def add_rect(slide, x, y, w, h, fill, line=None, radius=True, transparency=0):
    shape_type = 5 if radius else 1
    shape = slide.Shapes.AddShape(shape_type, x, y, w, h)
    shape.Fill.ForeColor.RGB = fill
    shape.Fill.Transparency = transparency
    if line is None:
        shape.Line.Visible = 0
    else:
        shape.Line.Visible = -1
        shape.Line.ForeColor.RGB = line
        shape.Line.Weight = 1
    return shape


def add_line(slide, x1, y1, x2, y2, color=None, weight=1.2, arrow=False):
    line = slide.Shapes.AddLine(x1, y1, x2, y2)
    line.Line.ForeColor.RGB = color or PALETTE["line"]
    line.Line.Weight = weight
    if arrow:
        line.Line.EndArrowheadStyle = 3
    return line


def add_card(slide, x, y, w, h, title, body="", accent=None):
    add_rect(slide, x, y, w, h, PALETTE["white"], PALETTE["line"])
    if accent:
        add_rect(slide, x, y, 5, h, accent, None, radius=False)
    add_text(slide, x + 14, y + 12, w - 28, 24, title, 15, PALETTE["ink"], True)
    if body:
        add_text(slide, x + 14, y + 42, w - 28, h - 50, body, 12.5, PALETTE["muted"])


def add_kicker(slide, text, page_no):
    add_text(slide, 34, 24, 360, 20, text, 10.5, PALETTE["blue"], True)
    add_text(slide, 878, 24, 48, 20, f"{page_no:02d}", 11, PALETTE["muted"], False, 3)


def add_title(slide, kicker, title, page_no, subtitle=None):
    add_kicker(slide, kicker, page_no)
    add_text(slide, 34, 54, 620, 44, title, 28, PALETTE["ink"], True)
    if subtitle:
        add_text(slide, 36, 98, 690, 28, subtitle, 13.5, PALETTE["muted"])


def add_bg(slide):
    add_rect(slide, 0, 0, W, H, PALETTE["bg"], None, radius=False)


def add_image(slide, path: Path, x, y, w, h):
    if path and path.exists():
        pic = slide.Shapes.AddPicture(str(path), 0, -1, x, y, w, h)
        return pic
    return None


def add_notes(slide, text: str):
    try:
        notes = slide.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange
        notes.Text = text
        notes.Font.Name = "Microsoft YaHei"
        notes.Font.Size = 12
    except Exception:
        pass


def add_bullets(slide, items, x=52, y=142, w=360, line_h=34, color=None):
    for i, item in enumerate(items):
        cy = y + i * line_h
        add_rect(slide, x, cy + 6, 8, 8, color or PALETTE["blue"], None)
        add_text(slide, x + 18, cy, w, 24, item, 15, PALETTE["ink"])


def add_pipeline(slide, items, x=72, y=300, w=150, gap=20):
    colors = [PALETTE["blue"], PALETTE["teal"], PALETTE["amber"], PALETTE["red"], PALETTE["blue"]]
    for i, item in enumerate(items):
        bx = x + i * (w + gap)
        add_rect(slide, bx, y, w, 72, PALETTE["white"], PALETTE["line"])
        add_rect(slide, bx, y, w, 5, colors[i % len(colors)], None, radius=False)
        add_text(slide, bx + 8, y + 24, w - 16, 28, item, 13, PALETTE["ink"], True, 2)
        if i < len(items) - 1:
            add_line(slide, bx + w + 4, y + 36, bx + w + gap - 4, y + 36, PALETTE["muted"], 1.2, True)


def add_metric_row(slide, metrics, x=58, y=132):
    card_w, card_h, gap = 154, 76, 14
    for i, (label, value) in enumerate(metrics):
        bx = x + i * (card_w + gap)
        add_card(slide, bx, y, card_w, card_h, label, "", None)
        add_text(slide, bx + 16, y + 34, card_w - 24, 30, value, 22, PALETTE["ink"], True)


def add_simple_bar_chart(slide, x, y):
    labels = ["A轮", "天使轮", "新三板", "战略融资", "B轮", "Pre-A轮"]
    values = [324, 289, 259, 198, 162, 114]
    max_v = max(values)
    for i, (lab, val) in enumerate(zip(labels, values)):
        yy = y + i * 30
        add_text(slide, x, yy - 3, 70, 18, lab, 10.5, PALETTE["muted"], False, 3)
        add_rect(slide, x + 82, yy, 220 * val / max_v, 14, PALETTE["blue"], None, radius=True)
        add_text(slide, x + 312, yy - 3, 44, 18, str(val), 10.5, PALETTE["muted"])


def add_graph_motif(slide, cx=700, cy=295, scale=1.0):
    nodes = [
        (0, 0, PALETTE["red"]),
        (-120, -70, PALETTE["teal"]),
        (120, -64, PALETTE["teal"]),
        (-150, 68, PALETTE["blue"]),
        (145, 84, PALETTE["blue"]),
        (0, -132, PALETTE["amber"]),
        (-40, 126, PALETTE["amber"]),
        (72, 140, PALETTE["teal"]),
    ]
    for dx, dy, _ in nodes[1:]:
        add_line(slide, cx, cy, cx + dx * scale, cy + dy * scale, rgb("#cbd5e1"), 1)
    for dx, dy, col in nodes:
        r = 12 if dx or dy else 18
        add_rect(slide, cx + dx * scale - r, cy + dy * scale - r, r * 2, r * 2, col, PALETTE["white"], radius=True)


def section_slide(slide, bg_img, page_no, title, subtitle):
    add_bg(slide)
    if bg_img:
        pic = add_image(slide, bg_img, 480, 0, 480, 540)
        if pic:
            add_rect(slide, 480, 0, 480, 540, PALETTE["bg"], None, radius=False, transparency=0.22)
    add_kicker(slide, "章节过渡", page_no)
    add_text(slide, 70, 170, 520, 70, title, 44, PALETTE["ink"], True)
    add_text(slide, 74, 244, 560, 34, subtitle, 18, PALETTE["muted"])
    add_rect(slide, 74, 300, 110, 6, PALETTE["blue"], None, radius=False)


def create_deck():
    bg_img, web_img = setup_assets()
    ppt = win32com.client.Dispatch("PowerPoint.Application")
    ppt.Visible = True
    pres = ppt.Presentations.Add()
    pres.PageSetup.SlideWidth = W
    pres.PageSetup.SlideHeight = H

    slides = []
    for _ in range(20):
        slides.append(pres.Slides.Add(pres.Slides.Count + 1, 12))

    # 1 Cover
    s = slides[0]
    add_bg(s)
    if bg_img:
        pic = add_image(s, bg_img, 410, 0, 550, 540)
        if pic:
            add_rect(s, 410, 0, 550, 540, PALETTE["bg"], None, radius=False, transparency=0.24)
    add_text(s, 50, 52, 420, 24, "金融知识图谱实验", 13, PALETTE["blue"], True)
    add_text(s, 50, 116, 560, 120, "金融投资事件知识图谱\n与大模型应用", 36, PALETTE["ink"], True)
    add_text(s, 54, 260, 520, 34, "基于 SmoothNLP 投资事件样本 2k 的抽取、建图与可视化展示", 16, PALETTE["muted"])
    add_metric_row(s, [("事件", "2000"), ("企业", "1647"), ("投资方", "1746")], 54, 350)
    add_graph_motif(s, 765, 300, 0.8)
    add_notes(s, "开场介绍项目主题：本作业围绕金融投资事件文本，完成从数据处理、大模型抽取、Neo4j 建图到网页展示的完整闭环。强调这是一个可运行的系统，而不是只停留在方案设计。")

    # 2 Task
    s = slides[1]
    add_bg(s); add_title(s, "任务理解", "作业要求被拆成四个可交付环节", 2, "从金融文本抽取实体与关系，并以网页呈现实验结果")
    add_pipeline(s, ["金融文本", "实体关系抽取", "知识图谱构建", "Neo4j 存储", "网页展示"], 70, 175, 144, 22)
    add_bullets(s, ["文本对象：投资事件资讯", "图谱对象：企业、投资方、融资事件、轮次", "展示对象：统计、搜索、图谱、详情"], 90, 320, 660)
    add_notes(s, "这一页说明我对作业的理解：不是单独做信息抽取，也不是只画图谱，而是要把抽取、存储、查询和展示串起来。后面的汇报就按这个闭环展开。")

    # 3 Goals
    s = slides[2]
    add_bg(s); add_title(s, "项目目标", "用稳定工程流程承接大模型能力", 3)
    add_card(s, 76, 158, 240, 190, "自动化处理", "读取 Excel 数据，完成日期、金额、投资方等字段清洗。", PALETTE["blue"])
    add_card(s, 360, 158, 240, 190, "图谱化表达", "把投资事件转化为实体、关系和属性，支持图数据库查询。", PALETTE["teal"])
    add_card(s, 644, 158, 240, 190, "可视化展示", "通过网页展示统计、实体列表、交互图谱和抽取详情。", PALETTE["amber"])
    add_notes(s, "本项目目标分为三层：先把数据处理稳定，再形成图谱结构，最后用页面证明实验结果可以被查看和交互。")

    # 4 Route
    s = slides[3]
    section_slide(s, bg_img, 4, "技术路线", "从事件文本到知识图谱展示的完整流程")
    add_pipeline(s, ["数据读取", "清洗标准化", "DeepSeek 抽取", "Neo4j 入库", "Web 展示"], 76, 355, 142, 22)
    add_notes(s, "这一页是章节页，也是整体技术路线。可以用一句话带过：先用结构化字段构建稳定底座，再用 DeepSeek 抽取补充，最后导入 Neo4j 并在网页中展示。")

    # 5 Dataset
    s = slides[4]
    add_bg(s); add_title(s, "数据集介绍", "SmoothNLP 投资事件样本提供了结构化字段和事件文本", 5)
    add_card(s, 52, 142, 360, 270, "字段结构", "事件资讯\n投资方\n融资方\n融资时间\n轮次\n金额", PALETTE["blue"])
    add_card(s, 456, 142, 420, 270, "数据特点", "共 2000 条投资事件\n字段完整，无缺失值\n事件文本可用于大模型抽取\n表格字段可作为弱标签校验", PALETTE["teal"])
    add_notes(s, "数据集本身比较适合这个任务，因为它既有事件原文，也有投资方、融资方、时间、轮次、金额等结构化字段。这样可以降低纯大模型抽取的不确定性。")

    # 6 Stats
    s = slides[5]
    add_bg(s); add_title(s, "数据探索结果", "样本规模足以支撑一张小型金融投资图谱", 6)
    add_metric_row(s, [("融资事件", "2000"), ("融资企业", "1647"), ("投资方", "1746"), ("轮次", "28"), ("金额披露", "979")], 54, 130)
    add_card(s, 54, 240, 410, 230, "融资轮次分布 Top 6", "", PALETTE["blue"])
    add_simple_bar_chart(s, 86, 298)
    add_card(s, 522, 240, 320, 230, "数据观察", "A轮、天使轮、新三板数量较多\n金额字段中“未披露”占比较高\n多投资方事件需要拆分为多条关系", PALETTE["amber"])
    add_notes(s, "这里汇报数据探索结论：总量是 2000 条，实体规模在几千节点量级。需要注意金额未披露较多，以及多投资方事件会带来一对多关系。")

    # 7 Model
    s = slides[6]
    add_bg(s); add_title(s, "图谱建模设计", "以融资事件为中心组织企业、投资方和轮次", 7)
    add_graph_motif(s, 470, 285, 1.0)
    add_card(s, 52, 150, 210, 80, "Company", "融资企业", PALETTE["blue"])
    add_card(s, 52, 255, 210, 80, "Investor", "投资机构或个人", PALETTE["teal"])
    add_card(s, 694, 150, 210, 80, "FinancingEvent", "融资事件", PALETTE["red"])
    add_card(s, 694, 255, 210, 80, "Round", "融资轮次", PALETTE["amber"])
    add_text(s, 318, 414, 330, 26, "金额、日期、原文作为事件属性保存", 16, PALETTE["muted"], False, 2)
    add_notes(s, "图谱建模的核心是把融资事件作为中心节点。企业、投资方、轮次都是围绕事件建立关系，金额和日期更适合作为事件属性。")

    # 8 Relations
    s = slides[7]
    add_bg(s); add_title(s, "核心关系设计", "关系名称直接对应投资事件语义", 8)
    add_pipeline(s, ["Investor", "FinancingEvent", "Company", "Round"], 125, 190, 145, 46)
    add_text(s, 165, 310, 640, 96, "PARTICIPATED_IN：投资方参与融资事件\nFINANCED_COMPANY：融资事件对应融资企业\nHAS_ROUND：融资事件所属轮次\nINVESTED_IN：投资方到企业的快捷关系", 16, PALETTE["ink"])
    add_notes(s, "这一页解释关系设计。三条主关系保证图谱语义清楚，INVESTED_IN 是为了查询便利额外建立的快捷关系。")

    # 9 Cleaning
    s = slides[8]
    add_bg(s); add_title(s, "数据清洗策略", "优先保留原文，同时提取可计算字段", 9)
    rows = [("日期", "融资时间", "YYYY-MM-DD"), ("金额", "3.5亿人民币", "currency=CNY, value=350000000"), ("未披露", "未披露", "不强行转数值"), ("英文机构", "Lightspeed Venture Partners", "避免按空格误拆")]
    add_card(s, 66, 138, 820, 300, "清洗前后对比", "", PALETTE["teal"])
    for i, (a, b, c) in enumerate(rows):
        y = 198 + i * 52
        add_text(s, 92, y, 96, 24, a, 14, PALETTE["blue"], True)
        add_text(s, 220, y, 260, 24, b, 14, PALETTE["ink"])
        add_text(s, 520, y, 320, 24, c, 14, PALETTE["muted"])
        add_line(s, 92, y + 34, 840, y + 34, PALETTE["line"])
    add_notes(s, "清洗策略不是为了把所有字段都数值化，而是保留信息。尤其是未披露和模糊金额，强行转数值反而会误导。英文机构名也做了保护。")

    # 10 LLM
    s = slides[9]
    add_bg(s); add_title(s, "大模型抽取方案", "DeepSeek 负责把事件文本转换为 JSON 结构", 10)
    add_card(s, 62, 142, 360, 280, "输入", "事件资讯原文\n表格融资方\n表格投资方\n表格时间、轮次、金额", PALETTE["blue"])
    add_card(s, 528, 142, 360, 280, "输出 JSON", "{\n  company,\n  investors,\n  financing_date,\n  round,\n  amount_text,\n  currency,\n  confidence\n}", PALETTE["teal"])
    add_line(s, 430, 282, 520, 282, PALETTE["blue"], 2, True)
    add_text(s, 432, 248, 86, 22, "DeepSeek", 14, PALETTE["blue"], True, 2)
    add_notes(s, "这里强调大模型不是直接替代数据表，而是对事件资讯做抽取和校验。输出被限制为 JSON，便于后续程序处理。")

    # 11 Fusion
    s = slides[10]
    add_bg(s); add_title(s, "大模型与结构化字段融合", "表格字段保证稳定，大模型增强语义抽取", 11)
    add_card(s, 68, 158, 250, 170, "结构化字段", "稳定、完整\n适合作为兜底", PALETTE["blue"])
    add_card(s, 356, 158, 250, 170, "DeepSeek 抽取", "从原文识别实体\n输出置信度", PALETTE["teal"])
    add_card(s, 644, 158, 250, 170, "统一结果", "processed_events.json\n驱动图谱和网页", PALETTE["amber"])
    add_line(s, 318, 240, 356, 240, PALETTE["muted"], 1.4, True)
    add_line(s, 606, 240, 644, 240, PALETTE["muted"], 1.4, True)
    add_bullets(s, ["JSON 解析失败时自动兜底", "置信度兼容数字、百分比和高/中/低", "抽取结果保留 provider 与 status"], 115, 380, 760, 28)
    add_notes(s, "融合策略是本项目比较实际的一点。大模型输出可能有格式波动，因此程序同时保留结构化字段兜底，并记录抽取来源和状态。")

    # 12 Example
    s = slides[11]
    add_bg(s); add_title(s, "抽取样例展示", "从一句投资资讯得到结构化事件", 12)
    add_card(s, 52, 134, 390, 300, "事件原文", "圣牧高科B轮获得红杉中国投资", PALETTE["blue"])
    add_card(s, 488, 134, 390, 300, "抽取结果", 'company: 圣牧高科\ninvestors: [红杉资本]\nfinancing_date: 2010-03-01\nround: B轮\namount_text: 未披露\nconfidence: 0.95', PALETTE["teal"])
    add_notes(s, "这一页用系统中真实展示过的样例说明抽取效果。原文较短，但仍能抽出融资企业、投资方、轮次和置信度。")

    # 13 Neo4j
    s = slides[12]
    add_bg(s); add_title(s, "Neo4j 存储实现", "图谱数据以命名空间方式安全写入数据库", 13)
    add_card(s, 56, 142, 250, 230, "入库策略", "使用 MERGE 避免重复\n使用 project_id 隔离数据\n支持重新导入和清空", PALETTE["amber"])
    add_graph_motif(s, 590, 270, 1.05)
    add_text(s, 472, 408, 290, 28, "已验证：FinancingEvent = 2000", 16, PALETTE["ink"], True, 2)
    add_notes(s, "Neo4j 导入时我加入了 project_id，原因是本机数据库里可能已有旧数据。这样可以避免误删或污染其他项目。")

    # 14 API
    s = slides[13]
    add_bg(s); add_title(s, "后端接口设计", "FastAPI 为网页提供统计、搜索和图谱数据", 14)
    apis = ["/api/overview", "/api/search", "/api/graph", "/api/nodes", "/api/event/{id}"]
    for i, api in enumerate(apis):
        add_card(s, 78 + (i % 2) * 410, 145 + (i // 2) * 92, 350, 68, api, ["总体统计", "实体和事件搜索", "图谱数据", "按类型查询节点", "事件详情"][i], [PALETTE["blue"], PALETTE["teal"], PALETTE["amber"], PALETTE["red"], PALETTE["blue"]][i])
    add_notes(s, "后端接口设计围绕网页功能展开。overview 支撑统计卡片和图表，search 和 graph 支撑交互图谱，nodes 支撑类似 Neo4j 的节点类型查询。")

    # 15 Web overview
    s = slides[14]
    add_bg(s); add_title(s, "网页展示总览", "实验结果以完整页面形式呈现", 15)
    add_image(s, web_img, 58, 128, 844, 330)
    add_rect(s, 58, 128, 844, 330, PALETTE["white"], PALETTE["line"], transparency=0.88)
    add_bullets(s, ["顶部统计卡片", "统计图表", "左侧实体信息查询", "中间图谱展示", "右侧事件详情"], 80, 470, 760, 20)
    add_notes(s, "这里可以切到系统页面做现场演示，也可以用截图说明页面结构。重点是网页不是单个图，而是包括统计、查询、图谱和详情。")

    # 16 Entity query
    s = slides[15]
    add_bg(s); add_title(s, "实体信息查询交互", "左侧栏模拟 Neo4j Browser 的 Nodes 面板", 16)
    add_card(s, 62, 138, 300, 322, "Nodes (5,421)", "*   融资企业   投资方\n融资事件   融资轮次\n\n投资方列表：\n未披露机构 · 472 条相关事件\n深创投 · 25 条相关事件\n红杉资本 · 18 条相关事件", PALETTE["amber"])
    add_card(s, 430, 160, 430, 240, "交互逻辑", "点击节点类型：列出该类型所有节点\n点击节点条目：自动搜索并更新图谱\n点击融资事件：在右侧展示事件详情", PALETTE["teal"])
    add_notes(s, "根据最新优化，左侧栏已经从简单筛选变成实体信息查询。它会显示各类节点数量，并能列出某类节点的全部内容。")

    # 17 Graph interaction
    s = slides[16]
    add_bg(s); add_title(s, "图谱交互展示", "搜索、全图样例和事件详情联动", 17)
    add_graph_motif(s, 500, 285, 1.25)
    add_card(s, 64, 150, 250, 210, "交互能力", "搜索企业或投资方\n查看全图样例\n重置图谱视图\n点击事件节点", PALETTE["blue"])
    add_card(s, 686, 150, 220, 210, "详情面板", "融资信息\n事件原文\n抽取来源\nJSON 结果", PALETTE["red"])
    add_notes(s, "图谱交互部分用于证明系统不是静态展示。搜索会改变中间图谱，点击事件节点会把右侧详情更新为对应事件。")

    # 18 Validation
    s = slides[17]
    add_bg(s); add_title(s, "实验验证", "从数据、接口、前端和 Neo4j 四个层面检查结果", 18)
    checks = ["Excel 成功读取 2000 条", "日期、金额、投资方清洗通过", "API 接口返回正常", "前端页面无控制台错误", "Neo4j 可连接并查询"]
    for i, check in enumerate(checks):
        y = 145 + i * 58
        add_rect(s, 100, y, 26, 26, PALETTE["teal"], None)
        add_text(s, 104, y + 2, 18, 18, "✓", 15, PALETTE["white"], True, 2)
        add_text(s, 146, y - 2, 620, 28, check, 18, PALETTE["ink"])
    add_notes(s, "这一页汇报验证结果。测试脚本已经通过，接口 smoke test 也通过，网页刷新后能够正常看到统计、图谱和详情。")

    # 19 Issues
    s = slides[18]
    add_bg(s); add_title(s, "问题与改进", "当前系统完成闭环，但仍有可提升空间", 19)
    issues = [("模糊金额", "建立区间估算或分档统计"), ("英文机构名", "引入机构词典和更细消歧"), ("未披露机构", "标记为特殊实体并降低展示权重"), ("同名实体", "结合行业、地区、上下文消歧")]
    for i, (a, b) in enumerate(issues):
        add_card(s, 72, 140 + i * 76, 300, 56, a, "", PALETTE["red"])
        add_line(s, 390, 168 + i * 76, 470, 168 + i * 76, PALETTE["muted"], 1.2, True)
        add_card(s, 488, 140 + i * 76, 360, 56, b, "", PALETTE["teal"])
    add_notes(s, "这里主动说明局限性。尤其是金额模糊、未披露机构和实体消歧，是金融知识图谱中比较典型的问题，后续可以继续迭代。")

    # 20 Summary
    s = slides[19]
    section_slide(s, bg_img, 20, "总结与展望", "从金融事件文本到可交互知识图谱的实验闭环")
    add_card(s, 82, 336, 230, 96, "完整闭环", "抽取、建图、入库、展示", PALETTE["blue"])
    add_card(s, 364, 336, 230, 96, "大模型增强", "DeepSeek 参与信息抽取", PALETTE["teal"])
    add_card(s, 646, 336, 230, 96, "可继续扩展", "实体消歧、图谱问答", PALETTE["amber"])
    add_notes(s, "最后总结三点：第一，完成了完整系统闭环；第二，大模型用于增强金融信息抽取；第三，后续可以继续扩展到实体消歧和图谱问答。")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if PPTX_PATH.exists():
        PPTX_PATH.unlink()
    pres.SaveAs(str(PPTX_PATH))
    pres.Close()
    ppt.Quit()
    return PPTX_PATH


if __name__ == "__main__":
    path = create_deck()
    print(path)
