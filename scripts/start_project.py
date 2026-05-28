from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from neo4j import GraphDatabase

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000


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


def merged_env() -> dict[str, str]:
    values = dict(os.environ)
    values.update(load_env(ROOT_DIR / ".env.local"))
    values.update(load_env(ROOT_DIR / ".env"))
    return values


def find_neo4j_bin(env: dict[str, str]) -> Path | None:
    configured = env.get("NEO4J_BIN")
    if configured and Path(configured).exists():
        return Path(configured)

    for raw in os.environ.get("PATH", "").split(os.pathsep):
        directory = Path(raw)
        for name in ("neo4j.ps1", "neo4j.bat", "neo4j"):
            candidate = directory / name
            if candidate.exists():
                return candidate

    candidates = []
    for base in (Path("E:/Program Files"), Path("C:/Program Files")):
        candidates.extend(base.glob("neo4j*/bin/neo4j.ps1"))
        candidates.extend(base.glob("Neo4j*/bin/neo4j.ps1"))
    return sorted(candidates, reverse=True)[0] if candidates else None


def neo4j_command(neo4j_bin: Path, action: str) -> list[str]:
    if neo4j_bin.suffix.lower() == ".ps1":
        return [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(neo4j_bin),
            action,
        ]
    return [str(neo4j_bin), action]


def bolt_port(env: dict[str, str]) -> int:
    uri = env.get("NEO4J_URI", "bolt://localhost:7687")
    if ":" not in uri.rsplit("/", 1)[-1]:
        return 7687
    return int(uri.rsplit(":", 1)[-1].split("/")[0])


def is_port_open(port: int, host: str = "127.0.0.1") -> bool:
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except OSError:
        return False


def wait_for_port(port: int, timeout_seconds: int) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if is_port_open(port):
            return True
        time.sleep(2)
    return False


def start_neo4j(env: dict[str, str], timeout_seconds: int) -> None:
    port = bolt_port(env)
    if is_port_open(port):
        print(f"Neo4j already listening on bolt port {port}.")
        return

    neo4j_bin = find_neo4j_bin(env)
    if not neo4j_bin:
        raise RuntimeError(
            "Could not find Neo4j executable. Set NEO4J_BIN in .env.local, "
            "for example: NEO4J_BIN=E:\\Program Files\\neo4j-community-2026.04.0\\bin\\neo4j.ps1"
        )

    print(f"Starting Neo4j with {neo4j_bin} ...")
    daemon = subprocess.run(neo4j_command(neo4j_bin, "start"), cwd=ROOT_DIR, check=False)
    if daemon.returncode == 0 and wait_for_port(port, min(20, timeout_seconds)):
        print(f"Neo4j is ready on bolt port {port}.")
        return

    print("Neo4j daemon start was not available. Falling back to background console mode ...")
    log_dir = ROOT_DIR / "outputs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = (log_dir / "neo4j-console.log").open("a", encoding="utf-8")
    creationflags = 0
    startupinfo = None
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(
            subprocess, "CREATE_NO_WINDOW", 0
        )
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    subprocess.Popen(
        neo4j_command(neo4j_bin, "console"),
        cwd=ROOT_DIR,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        creationflags=creationflags,
        startupinfo=startupinfo,
    )
    if not wait_for_port(port, timeout_seconds):
        raise RuntimeError(f"Neo4j did not open bolt port {port} within {timeout_seconds} seconds.")
    print(f"Neo4j is ready on bolt port {port}.")


def neo4j_event_count(env: dict[str, str]) -> int:
    project_id = env.get("NEO4J_PROJECT_ID", "smoothnlp_investment_kg")
    driver = GraphDatabase.driver(
        env.get("NEO4J_URI", "bolt://localhost:7687"),
        auth=(env.get("NEO4J_USER", "neo4j"), env.get("NEO4J_PASSWORD", "password")),
    )
    try:
        records, _, _ = driver.execute_query(
            "MATCH (n:FinancingEvent {project_id: $project_id}) RETURN count(n) AS count",
            project_id=project_id,
        )
        return int(records[0]["count"])
    finally:
        driver.close()


def ensure_processed_data() -> None:
    processed_path = ROOT_DIR / "outputs" / "processed_events.json"
    if processed_path.exists():
        return
    print("Processed data not found. Generating JSON data first ...")
    subprocess.run([sys.executable, "scripts/process_data.py"], cwd=ROOT_DIR, check=True)


def import_if_needed(env: dict[str, str], force: bool) -> None:
    ensure_processed_data()
    try:
        count = neo4j_event_count(env)
    except Exception as exc:
        raise RuntimeError(f"Neo4j is running, but authentication/query failed: {exc}") from exc

    if count > 0 and not force:
        print(f"Neo4j already has {count} FinancingEvent nodes. Skipping import.")
        return

    print("Importing processed graph data into Neo4j ...")
    subprocess.run([sys.executable, "scripts/import_neo4j.py"], cwd=ROOT_DIR, check=True)


def start_web(host: str, port: int) -> None:
    print(f"Starting web app at http://{host}:{port}")
    subprocess.run(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--reload",
            "--host",
            host,
            "--port",
            str(port),
        ],
        cwd=ROOT_DIR,
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Start Neo4j and the financial KG web app.")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--neo4j-timeout", type=int, default=90)
    parser.add_argument("--skip-neo4j", action="store_true", help="Start only the web app in JSON mode.")
    parser.add_argument("--skip-import", action="store_true", help="Start Neo4j but do not auto-import data.")
    parser.add_argument("--force-import", action="store_true", help="Run the Neo4j import even if data already exists.")
    args = parser.parse_args()

    env = merged_env()
    if not args.skip_neo4j:
        start_neo4j(env, args.neo4j_timeout)
        if not args.skip_import:
            import_if_needed(env, args.force_import)
    start_web(args.host, args.port)


if __name__ == "__main__":
    main()
