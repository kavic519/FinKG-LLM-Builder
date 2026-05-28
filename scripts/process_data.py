from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT_DIR / "data" / "SmoothNLP_investment_events_sample_2k.xlsx"
DEFAULT_OUTPUT = ROOT_DIR / "outputs" / "processed_events.json"


ROUND_SUFFIXES = (
    "Pre-IPO",
    "IPO上市",
    "战略融资",
    "定向增发",
    "股权转让",
    "新三板",
    "并购",
    "种子轮",
    "天使轮",
    "Pre-A轮",
    "Pre-B轮",
    "A+轮",
    "B+轮",
    "C+轮",
    "D+轮",
    "A轮",
    "B轮",
    "C轮",
    "D轮",
    "E轮",
    "F轮",
    "G轮",
    "未知",
    "未披露",
)


def normalize_date(raw: str) -> tuple[str, int]:
    date_text = str(raw).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
        return date_text, int(date_text[:4])
    parsed = pd.to_datetime(date_text, errors="raise")
    normalized = parsed.strftime("%Y-%m-%d")
    return normalized, int(normalized[:4])


def load_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def parse_amount(raw: str) -> dict[str, Any]:
    amount_text = str(raw).strip()
    if amount_text == "未披露":
        return {
            "amount_text": amount_text,
            "currency": "UNDISCLOSED",
            "amount_value": None,
            "amount_min": None,
            "amount_max": None,
            "is_disclosed": False,
        }

    currency = "OTHER"
    if "人民币" in amount_text:
        currency = "CNY"
    elif "美元" in amount_text:
        currency = "USD"
    elif "港元" in amount_text or "港币" in amount_text:
        currency = "HKD"

    unit = 1.0
    if "亿" in amount_text:
        unit = 100_000_000.0
    elif "千万" in amount_text:
        unit = 10_000_000.0
    elif "百万" in amount_text:
        unit = 1_000_000.0
    elif "万" in amount_text:
        unit = 10_000.0

    number_match = re.search(r"(\d+(?:\.\d+)?)", amount_text)
    if number_match:
        value = float(number_match.group(1)) * unit
        return {
            "amount_text": amount_text,
            "currency": currency,
            "amount_value": round(value, 2),
            "amount_min": round(value, 2),
            "amount_max": round(value, 2),
            "is_disclosed": True,
        }

    vague_ranges = {
        "数百万": (2_000_000.0, 9_000_000.0),
        "数千万": (20_000_000.0, 90_000_000.0),
        "数亿": (200_000_000.0, 900_000_000.0),
        "近千万": (8_000_000.0, 10_000_000.0),
    }
    for marker, (low, high) in vague_ranges.items():
        if marker in amount_text:
            return {
                "amount_text": amount_text,
                "currency": currency,
                "amount_value": None,
                "amount_min": low,
                "amount_max": high,
                "is_disclosed": True,
            }

    return {
        "amount_text": amount_text,
        "currency": currency,
        "amount_value": None,
        "amount_min": None,
        "amount_max": None,
        "is_disclosed": True,
    }


def find_investor_segment(source_text: str, company: str, round_name: str, amount_text: str) -> str:
    text = source_text.strip()
    starts = [f"{company}{round_name}获得", "获得"]
    start_index = -1
    for marker in starts:
        pos = text.find(marker)
        if pos >= 0:
            start_index = pos + len(marker)
            break
    if start_index < 0:
        return ""

    end_candidates = []
    for marker in ("投资", amount_text):
        if marker:
            pos = text.find(marker, start_index)
            if pos > start_index:
                end_candidates.append(pos)
    end_index = min(end_candidates) if end_candidates else len(text)
    return text[start_index:end_index].strip("等,，、 ;；")


def split_investors(raw: str, source_text: str, company: str, round_name: str, amount_text: str) -> list[str]:
    raw = str(raw).strip()
    if not raw:
        return ["未披露机构"]
    if raw in {"未披露", "未披露机构"}:
        return ["未披露机构"]

    segment = find_investor_segment(source_text, company, round_name, amount_text)
    if segment and re.search(r"[,，、;；]", segment):
        parts = re.split(r"[,，、;；]+", segment)
        return [part.strip() for part in parts if part.strip()]

    if re.search(r"[,，、;；]", raw):
        return [part.strip() for part in re.split(r"[,，、;；]+", raw) if part.strip()]

    tokens = [part for part in raw.split() if part]
    if len(tokens) <= 1:
        return [raw]

    ascii_tokens = sum(1 for token in tokens if re.fullmatch(r"[A-Za-z&.\-]+", token))
    if ascii_tokens / len(tokens) >= 0.6:
        return [raw]

    return tokens


def build_prompt(record: dict[str, Any]) -> str:
    return (
        "你是金融事件信息抽取助手。请只输出 JSON，不要输出解释。"
        "字段包括 company, investors, financing_date, round, amount_text, currency, confidence。"
        "confidence 必须是 0 到 1 之间的小数，例如 0.92，不能输出“高/中/低”。"
        "如果表格字段和原文冲突，以表格字段为准；投资方英文名称不要按空格拆开。\n\n"
        f"事件资讯：{record['source_text']}\n"
        f"表格融资方：{record['company']}\n"
        f"表格投资方：{record['investors_text']}\n"
        f"表格融资时间：{record['financing_date']}\n"
        f"表格轮次：{record['round']}\n"
        f"表格金额：{record['amount_text']}"
    )


def parse_confidence(value: Any) -> float:
    if value is None:
        return 0.8
    if isinstance(value, int | float):
        if math.isnan(float(value)):
            return 0.8
        return max(0.0, min(1.0, float(value)))

    text = str(value).strip()
    level_map = {
        "高": 0.9,
        "较高": 0.85,
        "中": 0.65,
        "中等": 0.65,
        "一般": 0.55,
        "低": 0.35,
        "较低": 0.3,
        "high": 0.9,
        "medium": 0.65,
        "low": 0.35,
    }
    if text.lower() in level_map:
        return level_map[text.lower()]
    if text in level_map:
        return level_map[text]

    number_match = re.search(r"\d+(?:\.\d+)?", text)
    if not number_match:
        return 0.8
    number = float(number_match.group(0))
    if "%" in text or number > 1:
        number = number / 100
    return max(0.0, min(1.0, number))


@dataclass
class DeepSeekClient:
    api_key: str
    model: str
    base_url: str
    timeout: float = 30.0

    async def extract(self, record: dict[str, Any]) -> dict[str, Any] | None:
        if not self.api_key:
            return None
        import httpx

        url = self.base_url.rstrip("/") + "/v1/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": "你只返回合法 JSON。"},
                {"role": "user", "content": build_prompt(record)},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return json.loads(content)


def normalize_llm_result(raw: dict[str, Any] | None, fallback: dict[str, Any]) -> dict[str, Any]:
    if not raw:
        return {
            "provider": "structured_fields",
            "status": "fallback",
            "company": fallback["company"],
            "investors": fallback["investors"],
            "financing_date": fallback["financing_date"],
            "round": fallback["round"],
            "amount_text": fallback["amount_text"],
            "currency": fallback["currency"],
            "confidence": 0.92,
        }

    investors = raw.get("investors") or fallback["investors"]
    if isinstance(investors, str):
        investors = [investors]
    return {
        "provider": "deepseek",
        "status": "ok",
        "company": raw.get("company") or fallback["company"],
        "investors": [str(item).strip() for item in investors if str(item).strip()],
        "financing_date": raw.get("financing_date") or fallback["financing_date"],
        "round": raw.get("round") or fallback["round"],
        "amount_text": raw.get("amount_text") or fallback["amount_text"],
        "currency": raw.get("currency") or fallback["currency"],
        "confidence": parse_confidence(raw.get("confidence")),
    }


def build_base_records(input_path: Path) -> list[dict[str, Any]]:
    df = pd.read_excel(input_path, dtype=str)
    expected = ["事件资讯", "投资方", "融资方", "融资时间", "轮次", "金额"]
    if list(df.columns) != expected:
        raise ValueError(f"Excel columns must be {expected}, got {list(df.columns)}")

    records: list[dict[str, Any]] = []
    for index, row in df.iterrows():
        amount = parse_amount(row["金额"])
        financing_date, year = normalize_date(row["融资时间"])
        investors = split_investors(
            row["投资方"],
            row["事件资讯"],
            row["融资方"],
            row["轮次"],
            row["金额"],
        )
        records.append(
            {
                "event_id": f"EVT-{index + 1:04d}",
                "source_text": str(row["事件资讯"]).strip(),
                "company": str(row["融资方"]).strip(),
                "investors_text": str(row["投资方"]).strip(),
                "investors": investors,
                "financing_date": financing_date,
                "year": year,
                "round": str(row["轮次"]).strip(),
                **amount,
            }
        )
    return records


async def enrich_records(
    records: list[dict[str, Any]],
    use_llm: bool,
    limit: int | None,
    concurrency: int = 5,
) -> list[dict[str, Any]]:
    env = load_env_file(ROOT_DIR / ".env.local") | load_env_file(ROOT_DIR / ".env")
    client = DeepSeekClient(
        api_key=env.get("DEEPSEEK_API_KEY", ""),
        model=env.get("DEEPSEEK_MODEL", "deepseek-v4-pro"),
        base_url=env.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    )
    max_count = len(records) if limit is None else min(limit, len(records))
    enriched: list[dict[str, Any] | None] = [None] * len(records)
    completed = 0
    progress_lock = asyncio.Lock()

    async def enrich_one(pos: int, record: dict[str, Any], semaphore: asyncio.Semaphore) -> None:
        nonlocal completed
        llm_result = None
        if use_llm:
            try:
                async with semaphore:
                    llm_result = await client.extract(record)
            except Exception as exc:
                llm_result = {"status": "error", "error": str(exc)}
        extraction = normalize_llm_result(llm_result if isinstance(llm_result, dict) else None, record)
        if isinstance(llm_result, dict) and llm_result.get("status") == "error":
            extraction["status"] = "error"
            extraction["error"] = llm_result["error"]
        final = dict(record)
        final["llm_extraction"] = extraction
        enriched[pos] = final
        if use_llm:
            async with progress_lock:
                completed += 1
                print(f"llm progress: {completed}/{max_count}", flush=True)

    semaphore = asyncio.Semaphore(max(1, concurrency))
    tasks = [
        asyncio.create_task(enrich_one(pos, record, semaphore))
        for pos, record in enumerate(records[:max_count])
    ]
    if tasks:
        await asyncio.gather(*tasks)

    for pos, record in enumerate(records[max_count:], start=max_count):
        extraction = normalize_llm_result(None, record)
        final = dict(record)
        final["llm_extraction"] = extraction
        enriched[pos] = final

    return [record for record in enriched if record is not None]


def write_graph_export(records: list[dict[str, Any]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    companies = sorted({r["company"] for r in records})
    investors = sorted({investor for r in records for investor in r["investors"]})
    rounds = sorted({r["round"] for r in records})
    graph = {
        "nodes": [
            *[{"id": f"company:{name}", "label": name, "type": "Company"} for name in companies],
            *[{"id": f"investor:{name}", "label": name, "type": "Investor"} for name in investors],
            *[{"id": f"round:{name}", "label": name, "type": "Round"} for name in rounds],
        ],
        "links": [],
    }
    for record in records:
        graph["nodes"].append(
            {"id": f"event:{record['event_id']}", "label": record["event_id"], "type": "FinancingEvent"}
        )
        graph["links"].append(
            {"source": f"event:{record['event_id']}", "target": f"company:{record['company']}", "type": "FINANCED_COMPANY"}
        )
        graph["links"].append(
            {"source": f"event:{record['event_id']}", "target": f"round:{record['round']}", "type": "HAS_ROUND"}
        )
        for investor in record["investors"]:
            graph["links"].append(
                {"source": f"investor:{investor}", "target": f"event:{record['event_id']}", "type": "PARTICIPATED_IN"}
            )
    graph_path = output_path.with_name("graph_export.json")
    graph_path.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding="utf-8")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Process SmoothNLP investment events.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--use-llm", action="store_true", help="Call DeepSeek for extraction enrichment.")
    parser.add_argument("--llm-limit", type=int, default=None, help="Limit live LLM calls for cost control.")
    parser.add_argument("--llm-concurrency", type=int, default=5, help="Concurrent DeepSeek requests.")
    args = parser.parse_args()

    records = build_base_records(args.input)
    enriched = await enrich_records(records, args.use_llm, args.llm_limit, args.llm_concurrency)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
    write_graph_export(enriched, args.output)

    print(
        json.dumps(
            {
                "events": len(enriched),
                "companies": len({r["company"] for r in enriched}),
                "investors": len({i for r in enriched for i in r["investors"]}),
                "rounds": len({r["round"] for r in enriched}),
                "output": str(args.output),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
