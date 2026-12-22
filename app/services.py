from __future__ import annotations

import json
import math
import os
import re
import tempfile
import time
from collections import deque
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

from dotenv import load_dotenv

from semantic_benchmark.rohub import build_benchmarks_query, build_published_runs_query

from . import cache, geometry

# Support a service-local .env file during development. Environment variables
# supplied by the runtime (for example, Podman's --env-file) take precedence.
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

CACHE_SECONDS = 300

_cache: tuple[float, list[dict[str, Any]]] | None = None
_benchmarks_cache: tuple[float, list[dict[str, Any]]] | None = None
_cache_lock = Lock()
# Benchmarks need one quick query; they must not wait while runs load.
_benchmarks_lock = Lock()
_sparql_log: deque[dict[str, Any]] = deque(maxlen=100)
_sparql_log_lock = Lock()
_sparql_log_sequence = 0

class UpstreamError(RuntimeError):
    pass


class RunNotFoundError(LookupError):
    pass


def _start_sparql_log(query: str) -> int:
    global _sparql_log_sequence
    with _sparql_log_lock:
        _sparql_log_sequence += 1
        identifier = _sparql_log_sequence
        _sparql_log.appendleft(
            {
                "id": identifier,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "query": query.strip(),
                "status": "running",
                "duration_ms": None,
                "error": None,
            }
        )
        return identifier


def _finish_sparql_log(
    identifier: int, started: float, error: Exception | None = None
) -> None:
    with _sparql_log_lock:
        entry = next((item for item in _sparql_log if item["id"] == identifier), None)
        if entry is not None:
            entry["status"] = "failed" if error else "succeeded"
            entry["duration_ms"] = round((time.monotonic() - started) * 1000, 1)
            entry["error"] = str(error) if error else None


def sparql_log() -> list[dict[str, Any]]:
    """Return a snapshot of recent SPARQL executions, newest first."""
    with _sparql_log_lock:
        return [dict(entry) for entry in _sparql_log]


def clear_sparql_log() -> None:
    with _sparql_log_lock:
        _sparql_log.clear()


@lru_cache(maxsize=1)
def _query_sparql():
    """Configure and return semantic-benchmark's production query helper."""
    from semantic_benchmark.rohub import configure_rohub, query_sparql

    configure_rohub(use_production_rohub=True)
    return query_sparql


def _sparql(query: str) -> list[dict[str, str | None]]:
    started = time.monotonic()
    log_identifier = _start_sparql_log(query)
    try:
        frame = _query_sparql()(query)
        result = frame.to_dict(orient="records")
    except Exception as error:
        _finish_sparql_log(log_identifier, started, error)
        raise UpstreamError("Could not query the production RoHub endpoint") from error
    _finish_sparql_log(log_identifier, started)
    return result


def _benchmark_uuid(benchmark_url: str) -> str:
    """Return the research-object UUID from the URL used by RoHub."""
    identifier = benchmark_url.rstrip("/").rsplit("/", 1)[-1]
    if not re.fullmatch(
        r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}",
        identifier,
    ):
        raise UpstreamError(f"Invalid benchmark RoHub URL: {benchmark_url}")
    return identifier


@lru_cache(maxsize=64)
def _benchmark_metadata(
    benchmark_url: str,
) -> dict[str, Any]:
    """Benchmark metadata, kept on disk: a benchmark research object does not change."""
    return cache.stored("benchmark-metadata", benchmark_url,
                        lambda: _download_benchmark_metadata(benchmark_url))


def _download_benchmark_metadata(benchmark_url: str) -> dict[str, Any]:
    """Download and load benchmark metadata with semantic-benchmark."""
    username = os.getenv("ROHUB_USERNAME")
    password = os.getenv("ROHUB_PASSWORD")
    if not username or not password:
        raise UpstreamError(
            "ROHUB_USERNAME and ROHUB_PASSWORD are required to load benchmark metadata"
        )

    from semantic_benchmark import BenchmarkLoader
    from semantic_benchmark.rohub import download_benchmark_resources

    identifier = _benchmark_uuid(benchmark_url)
    try:
        with tempfile.TemporaryDirectory(prefix="benchmark-metadata-") as directory:
            destination = f"{directory}/{identifier}.json"
            download_benchmark_resources(
                identifier,
                username=username,
                password=password,
                path=directory,
                semantic_resource_filename=destination,
                use_production_rohub=True,
            )
            benchmark = BenchmarkLoader(destination).load()

            def variable_metadata(variable: Any) -> dict[str, str | None]:
                return {
                    "name": variable.label or variable.id,
                    "unit": getattr(variable, "unit_iri", None) or variable.unit,
                }

            parameters = [
                variable_metadata(parameter)
                for parameter in (
                    benchmark.parameter_sets[0].parts if benchmark.parameter_sets else []
                )
            ]
            metrics = [variable_metadata(metric) for metric in benchmark.evaluates]
            return {
                "benchmark": benchmark.label or benchmark.id,
                "parameters": parameters,
                "metrics": metrics,
            }
    except Exception as error:
        raise UpstreamError(
            f"Could not load metadata for benchmark {identifier}"
        ) from error


@lru_cache(maxsize=128)
def _run_fields(graph: str, legacy: bool) -> tuple[list[str], list[str]]:
    from semantic_benchmark.rohub.provenance import (
        configure_rohub,
        discover_benchmark_fields,
    )

    try:
        configure_rohub(use_production_rohub=True)
        parameters, metrics = discover_benchmark_fields([graph], legacy=legacy)
    except Exception as error:
        raise UpstreamError(
            "Could not discover parameters and metrics for this run"
        ) from error

    return (
        [str(name) for name in parameters],
        [str(name) for name in metrics],
    )


def _discover_run_fields(run: dict[str, Any]) -> tuple[list[str], list[str]]:
    graph = run.get("graph")
    if not graph:
        raise UpstreamError("This run does not have a named graph")
    return _run_fields(graph, legacy=not run.get("is_provenance_run", False))


def _dynamic_query(
    parameters: list[str], metrics: list[str], graph: str, legacy: bool
) -> str:
    from semantic_benchmark.rohub.provenance import (
        build_dynamic_query,
        build_legacy_dynamic_query,
    )

    builder = build_legacy_dynamic_query if legacy else build_dynamic_query
    return builder(
        parameters=parameters,
        metrics=metrics,
        named_graphs=[graph],
    )


def _safe_variable_name(label: str) -> str:
    from semantic_benchmark.rohub.provenance import sanitize_variable_name

    return sanitize_variable_name(label)


def _json_value(value: Any) -> str | int | float | bool | None:
    if value is None:
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def query_run_values(run_id: str) -> dict[str, Any]:
    """Query parameter and metric values from one run's named graph (kept on
    disk: a published run does not change)."""
    found = cache.get("run-values", run_id)
    if found is not cache.MISSING:
        return found
    result = _query_run_values(run_id)
    cache.put("run-values", run_id, result)
    return result


def _query_run_values(run_id: str) -> dict[str, Any]:
    run = next((item for item in load_runs() if item.get("run_id") == run_id), None)
    if run is None:
        raise RunNotFoundError(f"Published run not found: {run_id}")

    parameters = [item["name"] for item in run.get("parameters") or []]
    metrics = [item["name"] for item in run.get("metrics") or []]
    graph = run.get("graph")
    if not graph:
        raise UpstreamError("This run does not have a named graph")
    if not parameters or not metrics:
        discovered_parameters, discovered_metrics = _discover_run_fields(run)
        if not parameters:
            parameters = discovered_parameters
        if not metrics:
            metrics = discovered_metrics
    if not parameters or not metrics:
        raise UpstreamError("This run does not define both parameters and metrics")

    columns = [
        {"key": _safe_variable_name(label), "label": label, "kind": kind}
        for kind, labels in (("parameter", parameters), ("metric", metrics))
        for label in labels
    ]
    query = _dynamic_query(
        parameters, metrics, graph, legacy=not run.get("is_provenance_run", False)
    )
    result_rows = _sparql(query)
    return {
        "run_id": run_id,
        "software_name": run.get("software_name"),
        "benchmark": run.get("benchmark") or run.get("benchmark_title"),
        "query": query.strip(),
        "columns": columns,
        "rows": [
            {
                **{column["key"]: _json_value(row.get(column["key"])) for column in columns},
                "__tool_name": _json_value(row.get("tool_name")),
            }
            for row in result_rows
        ],
    }


def load_run_metadata(run_id: str) -> dict[str, Any]:
    """Load parameter and metric metadata only when the UI requests it."""
    run = next((item for item in load_runs() if item.get("run_id") == run_id), None)
    if run is None:
        raise RunNotFoundError(f"Published run not found: {run_id}")
    benchmark_url = run.get("benchmark_url")
    if not benchmark_url:
        raise UpstreamError("This run does not have a benchmark RoHub URL")

    return _benchmark_metadata(benchmark_url)


def load_tool_parameters(run_id: str) -> list[dict[str, str | None]]:
    """Load tool inputs from the published run's named graph (kept on disk)."""
    found = cache.get("tool-parameters", run_id)
    if found is not cache.MISSING:
        return found
    result = _load_tool_parameters(run_id)
    cache.put("tool-parameters", run_id, result)
    return result


def _load_tool_parameters(run_id: str) -> list[dict[str, str | None]]:
    run = next((item for item in load_runs() if item.get("run_id") == run_id), None)
    if run is None:
        raise RunNotFoundError(f"Published run not found: {run_id}")
    graph = run.get("graph")
    if not graph:
        raise UpstreamError("This run does not have a named graph")

    from semantic_benchmark.rohub import build_tool_parameters_query

    rows = _sparql(build_tool_parameters_query(run_id, graph))
    return [
        {
            "name": _json_value(row.get("name")),
            "additional_type": _json_value(row.get("additional_type")),
            "default_value": _json_value(row.get("default_value")),
            "description": _json_value(row.get("description")),
        }
        for row in rows
    ]


def load_benchmark_metadata(benchmark_url: str) -> dict[str, Any]:
    """Load parameter and metric metadata for one benchmark URL."""
    return _benchmark_metadata(benchmark_url)


def load_runs(*, force: bool = False) -> list[dict[str, Any]]:
    """Load published runs and software metadata from their named graphs."""
    global _cache
    with _cache_lock:
        if not force and _cache and time.monotonic() - _cache[0] < CACHE_SECONDS:
            return _cache[1]

        from semantic_benchmark.rohub.provenance import (
            build_run_named_graphs_query,
            build_runs_with_tool_parameters_query,
        )

        query_rows = _sparql(build_published_runs_query())
        # A benchmark RO can have multiple research-problem annotations. Keep
        # one record per run and benchmark, independent of those annotations.
        rows_by_run = {}
        for row in query_rows:
            key = (row.get("run_id"), row.get("benchmark_url"))
            if key not in rows_by_run or (row.get("research_problem_uri") or "") < (
                rows_by_run[key].get("research_problem_uri") or ""
            ):
                rows_by_run[key] = row
        rows = list(rows_by_run.values())
        run_ids = [row["run_id"] for row in rows if row.get("run_id")]
        graphs = _sparql(build_run_named_graphs_query(run_ids)) if run_ids else []
        graphs.sort(key=lambda row: row.get("source") != "linked")
        graph_by_run: dict[str, str] = {}
        metadata_by_run: dict[str, dict[str, str | None]] = {}
        for graph_row in graphs:
            if graph_row.get("run_id") and graph_row.get("graph"):
                graph_by_run.setdefault(graph_row["run_id"], graph_row["graph"])
                metadata_by_run.setdefault(graph_row["run_id"], graph_row)
        parameter_rows = (
            _sparql(build_runs_with_tool_parameters_query(run_ids)) if run_ids else []
        )
        runs_with_tool_parameters = {
            row["run_id"]
            for row in parameter_rows
            if row.get("graph") == graph_by_run.get(row.get("run_id"))
        }

        result = [
            {
                "run_id": row.get("run_id"),
                "title": _json_value(row.get("title")),
                "description": _json_value(row.get("description")),
                "benchmark_url": row.get("benchmark_url"),
                "benchmark_title": _json_value(row.get("benchmark_title")),
                "research_problem_uri": row.get("research_problem_uri"),
                "branch_url": row.get("branch_url"),
                "graph": graph_by_run.get(row.get("run_id")),
                "software_name": _json_value(
                    metadata_by_run.get(row.get("run_id"), {}).get("software_name")
                ),
                "software_url": _json_value(
                    metadata_by_run.get(row.get("run_id"), {}).get("software_url")
                ),
                "software_version": _json_value(
                    metadata_by_run.get(row.get("run_id"), {}).get("software_version")
                ),
                "is_provenance_run": (
                    metadata_by_run.get(row.get("run_id"), {}).get("profile")
                    == "provenance"
                ),
                "has_tool_parameters": row.get("run_id") in runs_with_tool_parameters,
                "datePublished": row.get("datePublished"),
                "version": row.get("version"),
                "benchmark": "",
                "parameters": [],
                "metrics": [],
            }
            for row in rows
        ]
        result.sort(
            key=lambda row: (row["branch_url"] or "", row["software_name"] or "")
        )
        _cache = (time.monotonic(), result)
        return result


def load_benchmarks(*, force: bool = False) -> list[dict[str, Any]]:
    """Load benchmark objects independently of their published runs."""
    global _benchmarks_cache
    with _benchmarks_lock:
        if (
            not force
            and _benchmarks_cache
            and time.monotonic() - _benchmarks_cache[0] < CACHE_SECONDS
        ):
            return _benchmarks_cache[1]

        rows = _sparql(build_benchmarks_query())
        by_url: dict[str, dict[str, Any]] = {}
        for row in rows:
            url = row.get("benchmark_url")
            if url and (
                url not in by_url
                or (row.get("research_problem_uri") or "")
                < (by_url[url].get("research_problem_uri") or "")
            ):
                by_url[url] = {
                    "benchmark_url": url,
                    "benchmark_title": _json_value(row.get("benchmark_title")) or url,
                    "description": _json_value(row.get("description")),
                    "research_problem_uri": row.get("research_problem_uri"),
                    "version": _json_value(row.get("version")),
                    "repo": row.get("repo"),
                }
        result = sorted(
            by_url.values(),
            key=lambda row: (row["benchmark_title"] or "", row["version"] or ""),
        )
        _benchmarks_cache = (time.monotonic(), result)
        return result


# --- metadata for the validation platform (written by benchmantic) ----------
#
# A run's RO-Crate may hold JSON-LD files whose root entity "./" carries a
# `platformMetadata` block (semantic-benchmark copies the files a main
# profile lists under `metadata-files` into `metadata/`). The general file
# (scope "benchmark") holds the benchmark's fields; each software's file
# (scope "implementation") holds that software's method, solver, ...

PLATFORM_PROPERTY = "platformMetadata"


def _platform_block(document: Any) -> dict[str, Any] | None:
    """Return the platformMetadata block of a dataset JSON-LD document."""
    if not isinstance(document, dict):
        return None
    nodes = document.get("@graph")
    nodes = nodes if isinstance(nodes, list) else [document]
    for node in nodes:
        if not isinstance(node, dict) or node.get("@id") != "./":
            continue
        for key, block in node.items():
            if key == PLATFORM_PROPERTY or key.endswith(("/" + PLATFORM_PROPERTY, ":" + PLATFORM_PROPERTY)):
                if isinstance(block, dict) and "@value" in block:
                    block = block["@value"]
                if isinstance(block, str):
                    try:
                        block = json.loads(block)
                    except ValueError:
                        return None
                return block if isinstance(block, dict) else None
    return None


def _public(value: Any) -> Any:
    """Drop benchmantic's bookkeeping (keys starting with "_")."""
    if isinstance(value, dict):
        return {k: _public(v) for k, v in value.items() if not str(k).startswith("_")}
    if isinstance(value, list):
        return [_public(v) for v in value]
    return value


def collect_platform_metadata(directory: Path) -> dict[str, Any]:
    """Read every platform metadata file below `directory` (an unpacked
    RO-Crate) and combine them: the benchmark part and one entry per
    software implementation."""
    benchmark: dict[str, Any] = {}
    implementations: dict[str, Any] = {}
    files: list[str] = []
    for path in sorted(directory.rglob("*.json*")):
        if path.name == "ro-crate-metadata.json" or path.suffix not in (".json", ".jsonld"):
            continue
        try:
            block = _platform_block(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        if not block:
            continue
        files.append(path.relative_to(directory).as_posix())
        for name, impl in (block.get("implementations") or {}).items():
            implementations.setdefault(name, {}).update(_public(impl))
        for key, value in block.items():
            if key in ("implementations", "implementationFiles", "scope") or key.startswith("_"):
                continue
            if isinstance(value, dict) and isinstance(benchmark.get(key), dict):
                benchmark[key].update(_public(value))
            else:
                benchmark.setdefault(key, _public(value))
    return {"benchmark": benchmark, "implementations": implementations, "files": files}


@lru_cache(maxsize=64)
def _run_platform_metadata(run_id: str) -> dict[str, Any]:
    """A run's platform metadata, kept on disk: its RO-Crate does not change."""
    return cache.stored("platform-metadata", run_id, lambda: _download_run_platform_metadata(run_id))


def _download_run_platform_metadata(run_id: str) -> dict[str, Any]:
    username = os.getenv("ROHUB_USERNAME")
    password = os.getenv("ROHUB_PASSWORD")
    if not username or not password:
        raise UpstreamError(
            "ROHUB_USERNAME and ROHUB_PASSWORD are required to load run metadata"
        )
    from semantic_benchmark.rohub import download_benchmark_resources

    identifier = _benchmark_uuid(run_id)  # the run is a research object too
    try:
        with tempfile.TemporaryDirectory(prefix="run-crate-") as directory:
            download_benchmark_resources(
                identifier,
                username=username,
                password=password,
                path=directory,
                use_production_rohub=True,
            )
            metadata = collect_platform_metadata(Path(directory))
            geometry.keep_from_crate(run_id, Path(directory), metadata)
            return metadata
    except Exception as error:
        raise UpstreamError(f"Could not load the RO-Crate of run {identifier}") from error


_crates_read_again: set[str] = set()


def load_geometry(benchmark_url: str) -> tuple[bytes, str] | None:
    """The geometry picture of a benchmark: the copy in the RO-Crate of its
    newest result with metadata, else (older metadata) the original from
    Wikimedia Commons or GitHub, downloaded once by the server."""
    found = load_benchmark_platform_metadata(benchmark_url)
    run_id = found.get("run_id")
    part = ((found.get("benchmark") or {}).get("benchmark")) or {}
    if run_id and geometry.figure_name(part):
        picture = geometry.from_crate(run_id)
        if picture is None and run_id not in _crates_read_again:
            # read before the dashboard kept pictures: read the crate once more
            _crates_read_again.add(run_id)
            try:
                _download_run_platform_metadata(run_id)
            except UpstreamError:
                pass
            picture = geometry.from_crate(run_id)
        if picture:
            return picture
    return geometry.from_url(part.get("geometry_image"))


def load_platform_metadata(run_id: str) -> dict[str, Any]:
    """Platform metadata of one published run: benchmark fields and the
    run's software (method, solver, environment, ...). Empty parts when the
    run's crate has no metadata files (runs from before this was added)."""
    run = next((item for item in load_runs() if item.get("run_id") == run_id), None)
    if run is None:
        raise RunNotFoundError(f"Published run not found: {run_id}")
    return {"run_id": run_id, **_run_platform_metadata(run_id)}


def load_benchmark_platform_metadata(benchmark_url: str, tries: int = 3) -> dict[str, Any]:
    """The benchmark part of the platform metadata, for pages that show a
    benchmark before any result is chosen (tags, setup). Taken from the
    newest published runs of that benchmark (at most `tries`) that carry
    metadata files; empty when none does."""
    runs = sorted(
        (item for item in load_runs() if item.get("benchmark_url") == benchmark_url),
        key=lambda item: item.get("datePublished") or "",
        reverse=True,
    )
    for run in runs[:tries]:
        try:
            metadata = _run_platform_metadata(run["run_id"])
        except UpstreamError:
            continue
        if metadata.get("benchmark"):
            return {"benchmark_url": benchmark_url, "run_id": run["run_id"],
                    "benchmark": metadata["benchmark"]}
    return {"benchmark_url": benchmark_url, "run_id": None, "benchmark": {}}
