from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from neo4j import GraphDatabase

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT_DIR / "outputs" / "processed_events.json"


def load_env(path: Path) -> dict[str, str]:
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


def create_constraints(tx) -> None:
    tx.run(
        "CREATE CONSTRAINT kg_company_name IF NOT EXISTS "
        "FOR (n:Company) REQUIRE (n.project_id, n.name) IS UNIQUE"
    )
    tx.run(
        "CREATE CONSTRAINT kg_investor_name IF NOT EXISTS "
        "FOR (n:Investor) REQUIRE (n.project_id, n.name) IS UNIQUE"
    )
    tx.run(
        "CREATE CONSTRAINT kg_round_name IF NOT EXISTS "
        "FOR (n:Round) REQUIRE (n.project_id, n.name) IS UNIQUE"
    )
    tx.run(
        "CREATE CONSTRAINT kg_event_id IF NOT EXISTS "
        "FOR (n:FinancingEvent) REQUIRE (n.project_id, n.event_id) IS UNIQUE"
    )


def import_event(tx, event: dict[str, Any], project_id: str) -> None:
    tx.run(
        """
        MERGE (e:FinancingEvent {project_id: $project_id, event_id: $event_id})
        SET e.source_text = $source_text,
            e.financing_date = date($financing_date),
            e.year = $year,
            e.amount_text = $amount_text,
            e.currency = $currency,
            e.amount_value = $amount_value,
            e.amount_min = $amount_min,
            e.amount_max = $amount_max,
            e.is_disclosed = $is_disclosed,
            e.extraction_provider = $extraction_provider,
            e.extraction_status = $extraction_status
        MERGE (c:Company {project_id: $project_id, name: $company})
        MERGE (r:Round {project_id: $project_id, name: $round})
        MERGE (e)-[:FINANCED_COMPANY]->(c)
        MERGE (e)-[:HAS_ROUND]->(r)
        """,
        project_id=project_id,
        event_id=event["event_id"],
        source_text=event["source_text"],
        financing_date=event["financing_date"],
        year=event["year"],
        amount_text=event["amount_text"],
        currency=event["currency"],
        amount_value=event["amount_value"],
        amount_min=event["amount_min"],
        amount_max=event["amount_max"],
        is_disclosed=event["is_disclosed"],
        extraction_provider=event["llm_extraction"]["provider"],
        extraction_status=event["llm_extraction"]["status"],
        company=event["company"],
        round=event["round"],
    )
    for investor in event["investors"]:
        tx.run(
            """
            MATCH (e:FinancingEvent {project_id: $project_id, event_id: $event_id})
            MATCH (c:Company {project_id: $project_id, name: $company})
            MERGE (i:Investor {project_id: $project_id, name: $investor})
            MERGE (i)-[:PARTICIPATED_IN]->(e)
            MERGE (i)-[rel:INVESTED_IN]->(c)
            SET rel.last_date = date($financing_date),
                rel.last_round = $round,
                rel.last_amount_text = $amount_text,
                rel.currency = $currency
            """,
            project_id=project_id,
            event_id=event["event_id"],
            company=event["company"],
            investor=investor,
            financing_date=event["financing_date"],
            round=event["round"],
            amount_text=event["amount_text"],
            currency=event["currency"],
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Import processed investment events into Neo4j.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    args = parser.parse_args()

    env = load_env(ROOT_DIR / ".env.local") | load_env(ROOT_DIR / ".env")
    uri = env.get("NEO4J_URI", "bolt://localhost:7687")
    user = env.get("NEO4J_USER", "neo4j")
    password = env.get("NEO4J_PASSWORD", "password")
    project_id = env.get("NEO4J_PROJECT_ID", "smoothnlp_investment_kg")
    events = json.loads(args.input.read_text(encoding="utf-8"))

    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        with driver.session() as session:
            session.execute_write(create_constraints)
            for event in events:
                session.execute_write(import_event, event, project_id)
        print(json.dumps({"project_id": project_id, "imported_events": len(events)}, ensure_ascii=False))
    finally:
        driver.close()


if __name__ == "__main__":
    main()
