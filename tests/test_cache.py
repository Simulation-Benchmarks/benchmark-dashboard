"""What never changes once published is kept on disk and in the browser."""

from pathlib import Path

import pytest

from app import cache, services

RUN = "https://w3id.org/ro-id/0b6ad2b8-7ad4-4c55-9b8e-2b1f0c7f1a11"


@pytest.fixture(autouse=True)
def cache_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("DASHBOARD_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("DASHBOARD_CACHE", raising=False)
    services._run_platform_metadata.cache_clear()
    services._benchmark_metadata.cache_clear()
    return tmp_path / "cache"


def test_stored_once_and_read_back(cache_dir: Path) -> None:
    calls = []
    compute = lambda: calls.append(1) or {"value": [1, 2]}  # noqa: E731
    assert cache.stored("x", "key", compute) == {"value": [1, 2]}
    assert cache.stored("x", "key", compute) == {"value": [1, 2]}
    assert calls == [1]
    assert list((cache_dir / "x").glob("*.json"))


def test_errors_are_not_stored() -> None:
    def fail():
        raise services.UpstreamError("RoHub is down")

    with pytest.raises(services.UpstreamError):
        cache.stored("x", "key", fail)
    assert cache.get("x", "key") is cache.MISSING


def test_cache_can_be_turned_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DASHBOARD_CACHE", "off")
    calls = []
    cache.stored("x", "key", lambda: calls.append(1) or 1)
    cache.stored("x", "key", lambda: calls.append(1) or 1)
    assert calls == [1, 1]


def test_run_values_survive_a_restart(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(services, "_query_run_values", lambda run_id: calls.append(run_id) or {"run_id": run_id})
    assert services.query_run_values(RUN) == {"run_id": RUN}
    # a restart: nothing in memory, the disk still has it; no run list needed either
    monkeypatch.setattr(services, "load_runs", lambda: pytest.fail("the run list is not needed"))
    assert services.query_run_values(RUN) == {"run_id": RUN}
    assert calls == [RUN]


def test_platform_metadata_downloaded_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(services, "_download_run_platform_metadata",
                        lambda run_id: calls.append(run_id) or {"benchmark": {}, "implementations": {}, "files": []})
    services._run_platform_metadata(RUN)
    services._run_platform_metadata.cache_clear()  # as after a restart
    services._run_platform_metadata(RUN)
    assert calls == [RUN]


def test_browser_may_keep_published_results(monkeypatch: pytest.MonkeyPatch) -> None:
    from fastapi.testclient import TestClient

    from app import main

    monkeypatch.setattr(main, "query_run_values", lambda run_id: {"run_id": run_id, "rows": []})
    monkeypatch.setattr(main, "load_benchmark_platform_metadata", lambda url: {"benchmark": {}})
    monkeypatch.setattr(main, "load_runs", lambda force=False: [])
    client = TestClient(main.app)
    answer = client.get("/api/run-values", params={"run_id": RUN})
    assert answer.status_code == 200 and "immutable" in answer.headers["cache-control"]
    answer = client.get("/api/benchmark-platform-metadata", params={"benchmark_url": RUN})
    assert answer.headers["cache-control"] == "public, max-age=300"
    assert "cache-control" not in client.get("/api/runs").headers  # the lists stay live
