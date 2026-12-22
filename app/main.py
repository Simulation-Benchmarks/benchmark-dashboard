from fastapi import FastAPI, HTTPException, Query, Response

from .geometry import HEADERS as GEOMETRY_HEADERS
from .services import (
    RunNotFoundError,
    UpstreamError,
    load_benchmark_metadata,
    load_benchmarks,
    load_benchmark_platform_metadata,
    load_geometry,
    load_platform_metadata,
    clear_sparql_log,
    load_run_metadata,
    load_tool_parameters,
    load_runs,
    query_run_values,
    sparql_log,
)

# What a published result or benchmark research object returns never changes
# (a new run is a new research object), so browsers may keep it for good.
IMMUTABLE = "public, max-age=31536000, immutable"


def _keep(response: Response, policy: str = IMMUTABLE) -> None:
    response.headers["Cache-Control"] = policy


app = FastAPI(title="Semantic Benchmark Dashboard", version="0.1.0")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/runs")
def runs(refresh: bool = Query(False, description="Bypass the five-minute cache")):
    try:
        items = load_runs(force=refresh)
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"items": items, "count": len(items)}


@app.get("/api/benchmarks")
def benchmarks(refresh: bool = Query(False, description="Bypass the five-minute cache")):
    try:
        items = load_benchmarks(force=refresh)
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"items": items, "count": len(items)}


@app.get("/api/run-values")
def run_values(
    response: Response,
    run_id: str = Query(..., description="Published run IRI"),
):
    _keep(response)
    try:
        return query_run_values(run_id)
    except RunNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.get("/api/run-metadata")
def run_metadata(
    response: Response,
    run_id: str = Query(..., description="Published run IRI"),
):
    _keep(response)
    try:
        return load_run_metadata(run_id)
    except RunNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.get("/api/tool-parameters")
def tool_parameters(
    response: Response,
    run_id: str = Query(..., description="Published run IRI"),
):
    _keep(response)
    try:
        return {"items": load_tool_parameters(run_id)}
    except RunNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.get("/api/benchmark-metadata")
def benchmark_metadata(
    response: Response,
    benchmark_url: str = Query(..., description="Benchmark RoHub URL"),
):
    _keep(response)
    try:
        return load_benchmark_metadata(benchmark_url)
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.get("/api/sparql-log")
def recent_sparql_log():
    items = sparql_log()
    return {"items": items, "count": len(items)}


@app.delete("/api/sparql-log", status_code=204)
def delete_sparql_log():
    clear_sparql_log()


@app.get("/api/platform-metadata")
def platform_metadata(
    response: Response,
    run_id: str = Query(..., description="Published run IRI"),
):
    _keep(response)
    """Benchmark and software metadata from the run's RO-Crate (metadata/ files)."""
    try:
        return load_platform_metadata(run_id)
    except RunNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.get("/api/benchmark-geometry")
def benchmark_geometry(benchmark_url: str = Query(..., description="Benchmark RoHub URL")):
    """The benchmark's geometry picture (from its results' RO-Crates), with
    headers that keep an SVG from running anything."""
    picture = load_geometry(benchmark_url)
    if picture is None:
        raise HTTPException(status_code=404, detail="No geometry picture for this benchmark")
    data, kind = picture
    return Response(content=data, media_type=kind,
                    headers={**GEOMETRY_HEADERS, "Cache-Control": "public, max-age=300"})


@app.get("/api/benchmark-platform-metadata")
def benchmark_platform_metadata(
    response: Response,
    benchmark_url: str = Query(..., description="Benchmark RoHub URL"),
):
    # follows the newest result with metadata: may change when a new run arrives
    _keep(response, "public, max-age=300")
    """Benchmark fields (tags, setup, metrics) from the newest results with metadata."""
    return load_benchmark_platform_metadata(benchmark_url)
