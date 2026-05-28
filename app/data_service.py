from __future__ import annotations

import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import get_settings


def ensure_processed_path() -> Path:
    path = get_settings().processed_path
    if not path.exists():
        raise FileNotFoundError(
            f"Processed data not found at {path}. Run: python scripts/process_data.py"
        )
    return path


@lru_cache
def load_events() -> list[dict[str, Any]]:
    path = ensure_processed_path()
    return json.loads(path.read_text(encoding="utf-8"))


def overview() -> dict[str, Any]:
    events = load_events()
    companies = {event["company"] for event in events}
    investors = {investor for event in events for investor in event["investors"]}
    rounds = Counter(event["round"] for event in events)
    years = Counter(str(event["year"]) for event in events)
    currencies = Counter(event["currency"] for event in events)
    disclosed = sum(1 for event in events if event["is_disclosed"])
    top_investors = Counter(investor for event in events for investor in event["investors"])
    top_companies = Counter(event["company"] for event in events)

    return {
        "event_count": len(events),
        "company_count": len(companies),
        "investor_count": len(investors),
        "round_count": len(rounds),
        "amount_disclosed_count": disclosed,
        "amount_undisclosed_count": len(events) - disclosed,
        "round_distribution": rounds.most_common(),
        "year_distribution": sorted(years.items()),
        "currency_distribution": currencies.most_common(),
        "top_investors": top_investors.most_common(15),
        "top_companies": top_companies.most_common(15),
    }


def event_detail(event_id: str) -> dict[str, Any] | None:
    for event in load_events():
        if event["event_id"] == event_id:
            return event
    return None


def search_entities(query: str, limit: int = 20) -> dict[str, Any]:
    query = query.strip().lower()
    companies: dict[str, int] = defaultdict(int)
    investors: dict[str, int] = defaultdict(int)
    events: list[dict[str, Any]] = []
    for event in load_events():
        if (
            query in event["event_id"].lower()
            or query in event["company"].lower()
            or query in event["source_text"].lower()
        ):
            companies[event["company"]] += 1
            events.append(event)
        for investor in event["investors"]:
            if query in investor.lower():
                investors[investor] += 1
                events.append(event)

    seen: set[str] = set()
    deduped_events = []
    for event in events:
        if event["event_id"] not in seen:
            seen.add(event["event_id"])
            deduped_events.append(event)

    return {
        "companies": sorted(
            [{"name": name, "count": count} for name, count in companies.items()],
            key=lambda item: item["count"],
            reverse=True,
        )[:limit],
        "investors": sorted(
            [{"name": name, "count": count} for name, count in investors.items()],
            key=lambda item: item["count"],
            reverse=True,
        )[:limit],
        "events": deduped_events[:limit],
    }


def entity_events(kind: str, name: str) -> dict[str, Any]:
    matched = []
    for event in load_events():
        if kind == "company" and event["company"] == name:
            matched.append(event)
        elif kind == "investor" and name in event["investors"]:
            matched.append(event)
    return {"name": name, "kind": kind, "events": matched}


def graph_for_query(query: str = "", limit: int = 80) -> dict[str, Any]:
    events = load_events()
    if query:
        query_l = query.lower()
        filtered = [
            event
            for event in events
            if query_l in event["event_id"].lower()
            or query_l in event["company"].lower()
            or query_l in event["source_text"].lower()
            or any(query_l in investor.lower() for investor in event["investors"])
        ]
    else:
        filtered = sorted(events, key=lambda item: len(item["investors"]), reverse=True)
    filtered = filtered[:limit]

    nodes: dict[str, dict[str, Any]] = {}
    links: list[dict[str, Any]] = []

    def add_node(node_id: str, label: str, kind: str) -> None:
        nodes.setdefault(node_id, {"id": node_id, "label": label, "type": kind})

    for event in filtered:
        event_id = f"event:{event['event_id']}"
        company_id = f"company:{event['company']}"
        round_id = f"round:{event['round']}"
        add_node(event_id, event["event_id"], "FinancingEvent")
        add_node(company_id, event["company"], "Company")
        add_node(round_id, event["round"], "Round")
        links.append({"source": event_id, "target": company_id, "label": "FINANCED_COMPANY"})
        links.append({"source": event_id, "target": round_id, "label": "HAS_ROUND"})
        for investor in event["investors"]:
            investor_id = f"investor:{investor}"
            add_node(investor_id, investor, "Investor")
            links.append({"source": investor_id, "target": event_id, "label": "PARTICIPATED_IN"})

    return {"nodes": list(nodes.values()), "links": links, "events": filtered}


def node_summary() -> dict[str, Any]:
    events = load_events()
    companies = {event["company"] for event in events}
    investors = {investor for event in events for investor in event["investors"]}
    rounds = {event["round"] for event in events}
    counts = {
        "Company": len(companies),
        "FinancingEvent": len(events),
        "Investor": len(investors),
        "Round": len(rounds),
    }
    return {"total": sum(counts.values()), "counts": counts}


def nodes_by_type(node_type: str, offset: int = 0, limit: int | None = 120) -> dict[str, Any]:
    events = load_events()
    if node_type == "All":
        company_nodes = nodes_by_type("Company", limit=None)["nodes"]
        event_nodes = nodes_by_type("FinancingEvent", limit=None)["nodes"]
        investor_nodes = nodes_by_type("Investor", limit=None)["nodes"]
        round_nodes = nodes_by_type("Round", limit=None)["nodes"]
        nodes = [*company_nodes, *event_nodes, *investor_nodes, *round_nodes]
    elif node_type == "Company":
        counter = Counter(event["company"] for event in events)
        nodes = [
            {"id": f"company:{name}", "name": name, "type": node_type, "count": count}
            for name, count in counter.most_common()
        ]
    elif node_type == "Investor":
        counter = Counter(investor for event in events for investor in event["investors"])
        nodes = [
            {"id": f"investor:{name}", "name": name, "type": node_type, "count": count}
            for name, count in counter.most_common()
        ]
    elif node_type == "Round":
        counter = Counter(event["round"] for event in events)
        nodes = [
            {"id": f"round:{name}", "name": name, "type": node_type, "count": count}
            for name, count in counter.most_common()
        ]
    elif node_type == "FinancingEvent":
        nodes = [
            {
                "id": f"event:{event['event_id']}",
                "name": f"{event['event_id']} · {event['company']}",
                "type": node_type,
                "count": 1,
                "event_id": event["event_id"],
                "meta": f"{event['financing_date']} · {event['round']} · {event['amount_text']}",
            }
            for event in events
        ]
    else:
        raise ValueError(f"Unsupported node type: {node_type}")

    total = len(nodes)
    if limit is not None:
        nodes = nodes[offset : offset + limit]
    return {"type": node_type, "total": total, "offset": offset, "limit": limit, "nodes": nodes}
