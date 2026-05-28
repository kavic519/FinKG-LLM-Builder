from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import data_service
from app.config import ROOT_DIR
from app.neo4j_service import is_available

WEB_DIR = ROOT_DIR / "web"

app = FastAPI(title="金融投资事件知识图谱", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, object]:
    return {"status": "ok", "neo4j_available": is_available()}


@app.get("/api/overview")
def overview() -> dict[str, object]:
    return data_service.overview()


@app.get("/api/search")
def search(q: str = Query(..., min_length=1), limit: int = Query(20, ge=1, le=100)) -> dict[str, object]:
    return data_service.search_entities(q, limit)


@app.get("/api/graph")
def graph(q: str = "", limit: int = Query(80, ge=1, le=200)) -> dict[str, object]:
    return data_service.graph_for_query(q, limit)


@app.get("/api/nodes/summary")
def nodes_summary() -> dict[str, object]:
    return data_service.node_summary()


@app.get("/api/nodes")
def nodes(
    node_type: str = Query(..., pattern="^(All|Company|Investor|FinancingEvent|Round)$"),
    offset: int = Query(0, ge=0),
    limit: int = Query(120, ge=1, le=500),
) -> dict[str, object]:
    return data_service.nodes_by_type(node_type, offset=offset, limit=limit)


@app.get("/api/company/{name}")
def company(name: str) -> dict[str, object]:
    result = data_service.entity_events("company", name)
    if not result["events"]:
        raise HTTPException(status_code=404, detail="Company not found")
    return result


@app.get("/api/investor/{name}")
def investor(name: str) -> dict[str, object]:
    result = data_service.entity_events("investor", name)
    if not result["events"]:
        raise HTTPException(status_code=404, detail="Investor not found")
    return result


@app.get("/api/event/{event_id}")
def event(event_id: str) -> dict[str, object]:
    result = data_service.event_detail(event_id)
    if not result:
        raise HTTPException(status_code=404, detail="Event not found")
    return result
