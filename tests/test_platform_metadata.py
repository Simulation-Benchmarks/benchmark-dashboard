"""Platform metadata from a run's RO-Crate."""

import json
from pathlib import Path

import pytest

from app import services

RUN = "https://w3id.org/ro-id/0b6ad2b8-7ad4-4c55-9b8e-2b1f0c7f1a11"


def _file(path: Path, block: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "@context": ["https://w3id.org/ro/crate/1.1/context",
                     {"platformMetadata": {"@id": "https://example.org/platformMetadata", "@type": "@json"}}],
        "@graph": [{"@id": "./", "@type": "Dataset", "platformMetadata": block}],
    }))


def _crate(directory: Path) -> None:
    (directory / "ro-crate-metadata.json").write_text(json.dumps({"@graph": []}))
    _file(directory / "metadata" / "rc_metadata.jsonld", {
        "scope": "benchmark",
        "implementationFiles": {"dumux": "dumux/rc_dumux_metadata.jsonld"},
        "benchmark": {"title": "Rotating cylinders", "doi": "10.5281/zenodo.1"},
        "_sources": {"benchmark.title": "description"},
    })
    _file(directory / "metadata" / "rc_dumux_metadata.jsonld", {
        "scope": "implementation",
        "implementations": {"dumux": {"software_name": "DuMux", "software_version": "3.9",
                                      "solver": "UMFPack", "_ai": {"solver": 0.8}}},
    })
    (directory / "100_0_20_80").mkdir()
    (directory / "100_0_20_80" / "results.json").write_text('{"error": 0.1}')


def test_collect_platform_metadata(tmp_path: Path) -> None:
    _crate(tmp_path)
    result = services.collect_platform_metadata(tmp_path)
    assert result["files"] == ["metadata/rc_dumux_metadata.jsonld", "metadata/rc_metadata.jsonld"]
    assert result["benchmark"] == {"benchmark": {"title": "Rotating cylinders", "doi": "10.5281/zenodo.1"}}
    assert result["implementations"] == {
        "dumux": {"software_name": "DuMux", "software_version": "3.9", "solver": "UMFPack"}}


def test_crate_without_metadata_files(tmp_path: Path) -> None:
    (tmp_path / "ro-crate-metadata.json").write_text("{}")
    assert services.collect_platform_metadata(tmp_path) == {"benchmark": {}, "implementations": {}, "files": []}


def test_load_platform_metadata_downloads_the_run_crate(monkeypatch: pytest.MonkeyPatch) -> None:
    import semantic_benchmark.rohub as rohub

    calls = []

    def fake_download(identifier, *, username, password, path, use_production_rohub):
        calls.append(identifier)
        _crate(Path(path))
        return {}

    monkeypatch.setenv("ROHUB_USERNAME", "u")
    monkeypatch.setenv("ROHUB_PASSWORD", "p")
    monkeypatch.setattr(rohub, "download_benchmark_resources", fake_download, raising=False)
    monkeypatch.setattr(services, "load_runs", lambda: [{"run_id": RUN}])
    services._run_platform_metadata.cache_clear()

    result = services.load_platform_metadata(RUN)
    assert calls == ["0b6ad2b8-7ad4-4c55-9b8e-2b1f0c7f1a11"]
    assert result["run_id"] == RUN and result["implementations"]["dumux"]["solver"] == "UMFPack"

    with pytest.raises(services.RunNotFoundError):
        services.load_platform_metadata("https://w3id.org/ro-id/other")


def test_benchmark_platform_metadata_from_newest_run_with_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    bench = "https://w3id.org/ro-id/44444444-4444-4444-8444-444444444444"
    runs = [
        {"run_id": "new-without", "benchmark_url": bench, "datePublished": "2026-12-11T13:05"},
        {"run_id": "older-with", "benchmark_url": bench, "datePublished": "2026-12-11T13:02"},
        {"run_id": "other", "benchmark_url": "x", "datePublished": "2026-12-12"},
    ]
    found = {"new-without": {"benchmark": {}, "implementations": {}, "files": []},
             "older-with": {"benchmark": {"benchmark": {"research_field": "Fluid mechanics"}},
                            "implementations": {}, "files": ["m.jsonld"]}}
    monkeypatch.setattr(services, "load_runs", lambda: runs)
    monkeypatch.setattr(services, "_run_platform_metadata", lambda run_id: found[run_id])
    result = services.load_benchmark_platform_metadata(bench)
    assert result["run_id"] == "older-with"
    assert result["benchmark"]["benchmark"]["research_field"] == "Fluid mechanics"
    assert services.load_benchmark_platform_metadata("none")["benchmark"] == {}


SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>'


def test_geometry_picture_kept_from_the_crate_and_served(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from app import geometry
    from app.main import app

    monkeypatch.setenv("DASHBOARD_CACHE_DIR", str(tmp_path / "cache"))
    crate = tmp_path / "crate"
    crate.mkdir()
    _crate(crate)
    _file(crate / "metadata" / "rc_metadata.jsonld", {
        "scope": "benchmark", "benchmark": {"title": "Rotating cylinders", "geometry_figure": "rc_geometry.svg",
                                            "geometry_image_source": "wikimedia"}})
    (crate / "metadata" / "rc_geometry.svg").write_bytes(SVG)
    metadata = services.collect_platform_metadata(crate)
    assert geometry.keep_from_crate(RUN, crate, metadata)
    assert geometry.from_crate(RUN) == (SVG, "image/svg+xml")

    monkeypatch.setattr(services, "load_benchmark_platform_metadata",
                        lambda url: {"run_id": RUN, "benchmark": metadata["benchmark"]})
    response = TestClient(app).get("/api/benchmark-geometry", params={"benchmark_url": "https://w3id.org/ro-id/b"})
    assert response.status_code == 200 and response.content == SVG
    assert response.headers["content-type"].startswith("image/svg+xml")
    assert "default-src 'none'" in response.headers["content-security-policy"]
    assert response.headers["x-content-type-options"] == "nosniff"


def test_geometry_only_pictures_and_only_from_allowed_hosts(tmp_path: Path, monkeypatch) -> None:
    from app import geometry

    monkeypatch.setenv("DASHBOARD_CACHE_DIR", str(tmp_path / "cache"))
    crate = tmp_path / "crate"
    (crate / "metadata").mkdir(parents=True)
    (crate / "metadata" / "rc_geometry.svg").write_bytes(b"<html><script>alert(1)</script></html>")
    assert not geometry.keep_from_crate(RUN, crate, {"benchmark": {"benchmark": {"geometry_figure": "rc_geometry.svg"}}})
    assert not geometry.keep_from_crate(RUN, crate, {"benchmark": {"benchmark": {"geometry_figure": "‹Geometry picture›"}}})
    assert geometry.allowed("https://upload.wikimedia.org/wikipedia/commons/a/ab/x.svg")
    assert not geometry.allowed("http://upload.wikimedia.org/x.svg")
    assert not geometry.allowed("https://169.254.169.254/latest/meta-data")
    assert not geometry.allowed("https://example.org/x.png")
    assert geometry.from_url("https://example.org/x.png") is None


def test_no_geometry_picture_is_a_404(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setenv("DASHBOARD_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(services, "load_benchmark_platform_metadata",
                        lambda url: {"run_id": RUN, "benchmark": {"benchmark": {"title": "x"}}})
    assert TestClient(app).get("/api/benchmark-geometry", params={"benchmark_url": "u"}).status_code == 404
