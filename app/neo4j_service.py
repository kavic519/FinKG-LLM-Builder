from __future__ import annotations

from contextlib import contextmanager
from typing import Any

from neo4j import GraphDatabase

from app.config import get_settings


@contextmanager
def neo4j_driver():
    settings = get_settings()
    driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )
    try:
        yield driver
    finally:
        driver.close()


def is_available() -> bool:
    try:
        with neo4j_driver() as driver:
            driver.verify_connectivity()
        return True
    except Exception:
        return False


def run_read(query: str, **params: Any) -> list[dict[str, Any]]:
    with neo4j_driver() as driver:
        records, _, _ = driver.execute_query(query, params, database_=None)
        return [record.data() for record in records]
