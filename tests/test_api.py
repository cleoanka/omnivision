"""REST API doğrulama testleri.

main.app kullanılmaz (lifespan kamera + model açar). Bunun yerine yalnız
router'ı taşıyan yeni bir FastAPI uygulaması ve gerçek analiz modüllerini
taşıyan sahte bir pipeline kullanılır: kamera, model veya torch gerekmez.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import router
from core.modules.crossing import CrossingModule
from core.modules.speed import SpeedModule
from core.modules.zones import ZonesModule
from core.pipeline import validate_config_update

TRIANGLE = [[0.1, 0.1], [0.9, 0.1], [0.5, 0.9]]


class FakePipeline:
    """Route'ların dokunduğu yüzeyin küçük, kamerasız bir taklidi."""

    def __init__(self) -> None:
        self.zones = ZonesModule()
        self.crossing = CrossingModule()
        self.speed = SpeedModule()
        self.applied: list[dict] = []
        self.exports: list[tuple[float, str]] = []

    def apply_config(self, partial: dict) -> dict:
        # Gerçek Pipeline.apply_config ile aynı ön doğrulama
        validate_config_update(partial)
        self.applied.append(partial)
        return partial

    def export_detection_log(self, minutes: float, fmt: str) -> str:
        self.exports.append((minutes, fmt))
        return f"log.{fmt}"


@pytest.fixture
def pipeline() -> FakePipeline:
    return FakePipeline()


@pytest.fixture
def client(pipeline: FakePipeline) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.state.pipeline = pipeline
    return TestClient(app)


# ----- zone'lar ---------------------------------------------------------------


def test_add_and_delete_zone(client: TestClient, pipeline: FakePipeline):
    r = client.post(
        "/api/zones", json={"points": TRIANGLE, "name": "z", "threshold": 2}
    )
    assert r.status_code == 200
    zid = r.json()["zone"]["id"]
    assert len(pipeline.zones.export()) == 1

    r = client.delete(f"/api/zones/{zid}")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert pipeline.zones.export() == []


@pytest.mark.parametrize(
    "body",
    [
        {"points": [[0.1, 0.1], [0.9, 0.1]]},  # <3 nokta
        {"points": [[0.1, 0.1], [0.9, 0.1], [0.5]]},  # 2 elemanlı değil
        {"points": [[0.1, 0.1], [0.9, 0.1], [0.5, 1.5]]},  # 0..1 dışı
        {"points": TRIANGLE, "threshold": -1},
    ],
)
def test_invalid_zone_rejected(client: TestClient, pipeline: FakePipeline, body):
    r = client.post("/api/zones", json=body)
    assert r.status_code == 422
    assert pipeline.zones.export() == []


def test_zone_import_validates_and_round_trips(
    client: TestClient, pipeline: FakePipeline
):
    pipeline.zones.add_zone(TRIANGLE, "eski", 3)
    bad = {"zones": [{"points": TRIANGLE}, {"points": "bozuk"}]}
    assert client.post("/api/zones/import", json=bad).status_code == 422
    # Bozuk import mevcut zone'ları silmemeli
    assert [z["name"] for z in pipeline.zones.export()] == ["eski"]

    exported = client.get("/api/zones").json()["zones"]
    r = client.post("/api/zones/import", json={"zones": exported})
    assert r.status_code == 200
    assert r.json()["zones"][0]["points"] == TRIANGLE


# ----- config -----------------------------------------------------------------


@pytest.mark.parametrize(
    "data",
    [
        {"export_dir": "/tmp/evil"},
        {"server": {"host": "0.0.0.0"}},
        {"model": "../../tmp/evil.pt"},
        {"model": "/tmp/evil.pt"},
        {"model": "https://example.com/evil.pt"},
        {"not_a_key": 1},
    ],
)
def test_config_update_rejected(client: TestClient, pipeline: FakePipeline, data):
    r = client.post("/api/config", json={"data": data})
    assert r.status_code == 400
    assert pipeline.applied == []


def test_config_update_allowed(client: TestClient, pipeline: FakePipeline):
    data = {"confidence": 0.5, "model": "yolo26n.pt", "modules": {"speed": True}}
    r = client.post("/api/config", json={"data": data})
    assert r.status_code == 200
    assert pipeline.applied == [data]


# ----- çizgi, hız, export -----------------------------------------------------


def test_line_and_speed_validation(client: TestClient):
    assert (
        client.post(
            "/api/crossing/line", json={"x1": 0, "y1": 0.5, "x2": 1.2, "y2": 0.5}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/crossing/line", json={"x1": 0, "y1": 0.5, "x2": 1, "y2": 0.5}
        ).status_code
        == 200
    )
    assert (
        client.post("/api/speed/config", json={"real_distance_meters": 0}).status_code
        == 422
    )
    assert client.post("/api/speed/config", json={"line_a_y": 1.5}).status_code == 422


@pytest.mark.parametrize("body", [{"minutes": 0}, {"minutes": 1e9}, {"format": "xml"}])
def test_log_export_validation(client: TestClient, pipeline: FakePipeline, body):
    assert client.post("/api/export/log", json=body).status_code == 422
    assert pipeline.exports == []


def test_log_export_ok(client: TestClient, pipeline: FakePipeline):
    r = client.post("/api/export/log", json={"minutes": 2, "format": "csv"})
    assert r.status_code == 200
    assert pipeline.exports == [(2, "csv")]


# ----- CORS -------------------------------------------------------------------


def test_cors_only_allows_local_origins():
    # main import edilir ama TestClient context manager'sız kullanıldığından
    # lifespan (kamera + model) çalışmaz; /api/health pipeline'a dokunmaz.
    import main

    c = TestClient(main.app)
    port = int((main.config.get("server", {}) or {}).get("port", 8000))
    local = f"http://localhost:{port}"
    r = c.get("/api/health", headers={"Origin": local})
    assert r.headers.get("access-control-allow-origin") == local
    r = c.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers
