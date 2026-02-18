from __future__ import annotations

import importlib
import socket
import sys
from dataclasses import dataclass
from urllib.parse import urlparse

from app.config import Settings


@dataclass
class CheckResult:
    name: str
    ok: bool
    details: str


def _check_tcp(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _check_import(module_name: str) -> CheckResult:
    try:
        importlib.import_module(module_name)
        return CheckResult(module_name, True, "imported")
    except Exception as exc:  # pragma: no cover
        return CheckResult(module_name, False, f"{type(exc).__name__}: {exc}")


def run_doctor(
    *,
    check_neo4j: bool = False,
    check_kafka: bool = False,
    check_model_stack: bool = False,
    settings: Settings | None = None,
) -> int:
    cfg = settings or Settings()
    results: list[CheckResult] = []

    py_ok = sys.version_info >= (3, 10)
    results.append(CheckResult("python>=3.10", py_ok, sys.version.split()[0]))
    results.append(_check_import("app.schemas"))
    results.append(_check_import("app.detection.rules"))
    results.append(_check_import("app.training.synthetic"))

    if check_model_stack:
        results.append(_check_import("torch"))
        results.append(_check_import("torch_geometric"))
        results.append(_check_import("app.models.gnn"))

    if check_neo4j:
        parsed = urlparse(cfg.neo4j_uri)
        host = parsed.hostname or "localhost"
        port = parsed.port or 7687
        ok = _check_tcp(host, port)
        results.append(CheckResult("neo4j_tcp", ok, f"{host}:{port}"))

    if check_kafka:
        servers = [item.strip() for item in cfg.kafka_bootstrap_servers.split(",") if item.strip()]
        if not servers:
            results.append(CheckResult("kafka_tcp", False, "No KAFKA_BOOTSTRAP_SERVERS configured"))
        else:
            server_checks = []
            for server in servers:
                if ":" in server:
                    host, raw_port = server.rsplit(":", 1)
                    port = int(raw_port)
                else:
                    host = server
                    port = 9092
                server_checks.append((server, _check_tcp(host, port)))
            ok = any(status for _, status in server_checks)
            details = ", ".join(f"{server}={'ok' if status else 'fail'}" for server, status in server_checks)
            results.append(CheckResult("kafka_tcp", ok, details))

    all_ok = all(item.ok for item in results)
    for item in results:
        status = "OK" if item.ok else "FAIL"
        print(f"[doctor] {status:<4} {item.name}: {item.details}")
    print(f"[doctor] overall={'OK' if all_ok else 'FAIL'}")
    return 0 if all_ok else 1
