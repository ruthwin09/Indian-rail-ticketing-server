from fastapi.testclient import TestClient

from api.server import app

client = TestClient(app)


def test_health_and_frontend():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    home = client.get("/")
    assert home.status_code == 200
    assert "Indian Rail Ticketing Server" in home.text


def test_simulate_sweep_and_subsystems():
    sim = client.post("/api/simulate", json={"num_requests": 300, "num_cores": 2})
    assert sim.status_code == 200
    data = sim.json()
    assert "kpis" in data and "cache" in data and "ieee754_fee" in data

    sw = client.post("/api/sweep", json={"config": {"num_requests": 300}, "sweep_axis": "l1_size"})
    assert sw.status_code == 200
    assert len(sw.json()["points"]) >= 3

    fare = client.post("/api/ieee754/fare", json={"base_fare": 1200.5, "train_class": "2A"})
    assert fare.status_code == 200
    assert len(fare.json()["rounding_comparison"]) == 4

    io = client.post("/api/io/compare", json={"transfer_size_bytes": 2048})
    assert io.status_code == 200
    assert len(io.json()["modes"]) == 4

    hw = client.post("/api/hardware/tag-comparator", json={"address": 0x041248})
    assert hw.status_code == 200
    assert hw.json()["or_gate_cache_hit"] == 1

    arts = client.get("/api/hardware/artifacts")
    assert arts.status_code == 200
    assert len(arts.json()["artifacts"]) >= 7


def test_api_exception_handling():
    bad_cfg = client.post("/api/simulate", json={"l1_size_bytes": 3000})
    assert bad_cfg.status_code == 400
    assert bad_cfg.json()["error"] == "INVALID_CONFIGURATION"

    fp_ovf = client.post(
        "/api/ieee754/alu",
        json={"operand_a": 3.4e38, "operand_b": 10.0, "operation": "mul", "trap_exceptions": True},
    )
    assert fp_ovf.status_code == 400
    assert fp_ovf.json()["error"] == "FP_OVERFLOW"
