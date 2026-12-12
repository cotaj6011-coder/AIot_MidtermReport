"""Build a small, reviewable source/demo release without publishing or touching live data."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DEPLOYMENT = ROOT / "final/deployment"
DATA = DEPLOYMENT / "demo_data"
RELEASE = DEPLOYMENT / "release"
SOURCE_ZIP = RELEASE / "ParkLens_Final_Source_20261205.zip"
SNAPSHOT_ZIP = RELEASE / "ParkLens_Frozen_Snapshots_20261205.zip"


def json_file(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def prepare_demo_data() -> dict:
    from tools.capture_taichung import init_database

    summary = json_file(ROOT / "final/evidence/summary.json")
    replay = json_file(ROOT / "final/evidence/replay_results.json")
    DATA.mkdir(parents=True, exist_ok=True)
    database = DATA / "capture.sqlite3"
    assert database.resolve().is_relative_to(DEPLOYMENT.resolve())
    # This is only the generated bundle database; the production database is read-only.
    database.unlink(missing_ok=True)
    source = sqlite3.connect((ROOT / "data/taichung_capture/capture.sqlite3").as_uri() + "?mode=ro", uri=True)
    target = init_database(database)
    snapshots = []
    try:
        for name, item in replay["snapshot_manifest"].items():
            row = source.execute("""SELECT source_updated_at,quality_json FROM observations
                WHERE source=? AND observed_at=? AND sha256=?""", (name, item["observed_at"], item["sha256"])).fetchone()
            if row is None:
                raise ValueError(f"Frozen evidence observation is missing: {name}")
            original = ROOT / item["raw_path"]
            raw = original.read_bytes()
            if digest(raw) != item["sha256"]:
                raise ValueError(f"Frozen evidence hash mismatch: {name}")
            (DATA / f"{name}.json").write_bytes(raw)
            runtime_path = f"data/taichung_capture/raw/demo/{name}.json"
            target.execute("INSERT INTO payloads VALUES(?,?,?,?,?,?,?)",
                           (name, item["sha256"], item["observed_at"], row[0], runtime_path, len(raw), row[1]))
            target.execute("""INSERT INTO capture_events(source,observed_at,sha256,http_status,duplicate_payload,success,error,elapsed_seconds)
                VALUES(?,?,?,?,?,?,?,?)""", (name, item["observed_at"], item["sha256"], 200, 0, 1, None, 0))
            target.execute("""INSERT INTO observations(source,observed_at,sha256,source_updated_at,raw_path,quality_json,duplicate_payload)
                VALUES(?,?,?,?,?,?,?)""", (name, item["observed_at"], item["sha256"], row[0], runtime_path, row[1], 0))
            snapshots.append({"source": name, "bundle_file": f"{name}.json", "runtime_raw_path": runtime_path,
                              "original_raw_path": item["raw_path"], "sha256": item["sha256"], "bytes": len(raw),
                              "observed_at": item["observed_at"], "source_updated_at": row[0], "records": item["records"]})
        target.commit()
        target.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        target.execute("PRAGMA journal_mode=DELETE")
        integrity = target.execute("PRAGMA quick_check").fetchone()[0]
    finally:
        target.close()
        source.close()
    manifest = {"data_cutoff_taipei": summary["data_cutoff_taipei"], "mode": "fixed_snapshot_demo",
                "database_observations": 2, "database_payloads": 2, "database_quick_check": integrity,
                "database_sha256": digest(database.read_bytes()), "snapshots": snapshots,
                "scope": "New small database containing only these two source observations; not the production "
                         "capture database, full history, live data, or a training dataset. Synthetic event elapsed time is zero.",
                "license_record": "final/evidence/provenance.json; retained prior official open-data license record"}
    save_json(DATA / "snapshot_manifest.json", manifest)
    return manifest


def pin_runtime() -> None:
    from packaging.markers import default_environment
    from packaging.requirements import Requirement

    environment = default_environment()
    environment.update({"platform_system": "Linux", "sys_platform": "linux", "os_name": "posix",
                        "python_version": "3.11", "python_full_version": "3.11.0", "extra": ""})
    pending = ["fastapi", "httpx", "uvicorn"]
    versions = {}
    while pending:
        name = pending.pop()
        canonical = re.sub(r"[-_.]+", "-", name).lower()
        if canonical in versions:
            continue
        distribution = importlib.metadata.distribution(name)
        versions[canonical] = distribution.version
        for requirement in distribution.requires or []:
            parsed = Requirement(requirement)
            if not parsed.marker or parsed.marker.evaluate(environment):
                pending.append(parsed.name)
    content = "# Exact runtime versions from the validated Python 3.11 environment.\n"
    content += "# Linux-compatible dependency closure; training/data-analysis dependencies intentionally excluded.\n"
    content += "\n".join(f"{name}=={version}" for name, version in sorted(versions.items())) + "\n"
    (DEPLOYMENT / "requirements-runtime.txt").write_text(content, encoding="utf-8")


def release_files() -> dict[str, bytes]:
    files: set[Path] = set()
    for folder in ("src", "tools", "tests", "config", "examples", "web/backend", "web/frontend"):
        files.update(path for path in (ROOT / folder).rglob("*") if path.is_file())
    for path in ROOT.glob("*.md"):
        if path.name not in {"REVIEW_REPORT.md", "REVIEW_RESOLUTION.md", "PLAN.md"}:
            files.add(path)
    files.update(ROOT / name for name in ("pyproject.toml", "predict.py", ".gitignore", "render.yaml", ".dockerignore"))
    files.update(ROOT / "docs" / name for name in ("architecture.md", "flowchart.md"))
    files.update(ROOT / name for name in ("data/README.md", "data/historical/new_taipei_roadside/README.md"))
    files.update(path for path in (ROOT / "final").glob("*.md"))
    for folder in ("final/evidence", "final/paper", "final/report", "final/presentation", "final/infographic", "final/deployment"):
        files.update(path for path in (ROOT / folder).rglob("*") if path.is_file())
    excluded_parts = {"node_modules", "__pycache__", ".git", ".venv", "venv", "rendered", "release", "logs", "audio", "video"}
    excluded_extensions = {".pyc", ".log", ".jsonl", ".zip", ".joblib", ".parquet", ".duckdb", ".tsbuildinfo", ".wav", ".mp4"}
    secret_signature = re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----)")
    content = {}
    for path in sorted(files):
        relative = path.relative_to(ROOT)
        if any(part in excluded_parts or (part.startswith(".") and part not in {".gitignore", ".dockerignore"}) or part.startswith("_smoke") for part in relative.parts):
            continue
        if path.suffix.lower() in excluded_extensions or path.name in {"package_manifest.json", "release_manifest.json", "portable_model.json"}:
            continue
        if path.name == ".env" or (".env" in path.name and not path.name.endswith(".example")):
            continue
        if path.suffix in {".sqlite3", ".db"} and path != DATA / "capture.sqlite3":
            continue
        data = path.read_bytes()
        if path.suffix.lower() in {".py", ".json", ".ts", ".tsx", ".ps1", ".md", ".yaml", ".yml", ".toml"} and secret_signature.search(data):
            raise ValueError(f"Credential signature detected in proposed package file: {relative.as_posix()}")
        content[relative.as_posix()] = data
    return content


def write_source_zip() -> dict:
    content = release_files()
    manifest = {"created_at_utc": datetime.now(timezone.utc).isoformat(),
                "data_cutoff_taipei": json_file(DATA / "snapshot_manifest.json")["data_cutoff_taipei"],
                "files": [{"path": name, "bytes": len(data), "sha256": digest(data)} for name, data in content.items()],
                "exclusions": ["Git metadata", "node_modules/venv", "production databases/raw/history", "model weights",
                               "execution/chat logs", "real .env files", "private-key/token signatures", "rendered QA pages", "video/audio"]}
    save_json(DEPLOYMENT / "package_manifest.json", manifest)
    content["final/deployment/package_manifest.json"] = (DEPLOYMENT / "package_manifest.json").read_bytes()
    with zipfile.ZipFile(SOURCE_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in content.items():
            archive.writestr("ParkLens_Final_Source/" + name, data)
    return {"files": len(content), "uncompressed_bytes": sum(map(len, content.values()))}


def request_json(url: str, payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.status, json.load(response)


def smoke_extracted_release() -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="_smoke_", dir=DEPLOYMENT) as temporary:
        temporary_path = Path(temporary).resolve()
        assert temporary_path.is_relative_to(DEPLOYMENT.resolve())
        with zipfile.ZipFile(SOURCE_ZIP) as archive:
            archive.extractall(temporary_path)
        package = temporary_path / "ParkLens_Final_Source"
        with socket.socket() as available:
            available.bind(("127.0.0.1", 0))
            port = available.getsockname()[1]
        environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "TAICHUNG_ALLOWED_HOSTS": "127.0.0.1,localhost"}
        process = subprocess.Popen([sys.executable, "final/deployment/start_demo.py", "--port", str(port)], cwd=package,
                                   env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   encoding="utf-8", errors="replace",
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        checks = {}
        try:
            base = f"http://127.0.0.1:{port}"
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError("Packaged demo process exited before readiness: " + process.communicate()[1][-1500:])
                try:
                    status, health = request_json(base + "/api/health")
                    break
                except (urllib.error.URLError, TimeoutError):
                    time.sleep(0.1)
            else:
                raise RuntimeError("Packaged demo did not become ready within 15 seconds")
            checks["health"] = {"http_status": status, "response": health}
            with urllib.request.urlopen(base + "/", timeout=10) as response:
                page = response.read().decode()
                checks["frontend"] = {"http_status": response.status, "contains_root_element": 'id="root"' in page}
            status, operations = request_json(base + "/api/operations/status")
            checks["operations"] = {"http_status": status, "observations": {k: v["observations"] for k, v in operations["sources"].items()}}
            query = {"destination": {"label": "Taichung City Hall", "lat": 24.1618, "lng": 120.6466},
                     "radius_km": 1.5, "max_walk_km": 1.5, "parking_type": "roadside", "top_k": 5,
                     "replay_at_snapshot": True, "refresh_if_stale": False}
            status, answer = request_json(base + "/api/agent/query", query)
            checks["roadside_replay"] = {"http_status": status, "status": answer["status"],
                                         "recommendations": len(answer["recommendations"]), "mode": answer["mode"],
                                         "future_prediction_disabled": all(r["future_availability"]["status"] == "DISABLED" for r in answer["recommendations"])}
            status, refresh = request_json(base + "/api/data/refresh", {"source": "all"})
            checks["refresh_suppressed"] = {"http_status": status, "sources": refresh["sources"]}
            database = package / "data/taichung_capture/capture.sqlite3"
            con = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
            checks["database_observations_after_queries"] = con.execute("SELECT count(*) FROM observations").fetchone()[0]
            con.close()
            assert checks["health"]["response"]["database"] == "ok"
            assert checks["frontend"]["contains_root_element"]
            assert checks["operations"]["observations"] == {"offstreet": 1, "roadside": 1}
            assert checks["roadside_replay"]["status"] == "ok" and checks["roadside_replay"]["recommendations"] == 5
            assert all(not s["network_request"] and s["action"] == "refresh_suppressed" for s in refresh["sources"].values())
            assert checks["database_observations_after_queries"] == 2
        finally:
            process.terminate()
            try:
                process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
    return {"tested_at_utc": datetime.now(timezone.utc).isoformat(), "successful": True,
            "elapsed_seconds": time.perf_counter() - started,
            "environment": "Freshly extracted directory, actual HTTP server, existing validated Python environment; no dependency reinstall.",
            "docker_engine_found": bool(shutil.which("docker") or shutil.which("podman")),
            "docker_image_build_tested": False,
            "checks": checks}


def main() -> None:
    RELEASE.mkdir(parents=True, exist_ok=True)
    data = prepare_demo_data()
    pin_runtime()
    write_source_zip()
    validation = smoke_extracted_release()
    save_json(DEPLOYMENT / "deployment_validation.json", validation)
    source_stats = write_source_zip()
    with zipfile.ZipFile(SNAPSHOT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(DATA.iterdir()):
            if path.is_file():
                archive.write(path, "demo_data/" + path.name)
    release = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "data_cutoff_taipei": data["data_cutoff_taipei"],
               "source": source_stats, "smoke_test_successful": validation["successful"], "docker_build_tested": False,
               "archives": [{"path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size,
                             "sha256": digest(path.read_bytes())} for path in (SOURCE_ZIP, SNAPSHOT_ZIP)]}
    save_json(DEPLOYMENT / "release_manifest.json", release)
    print(json.dumps(release, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
