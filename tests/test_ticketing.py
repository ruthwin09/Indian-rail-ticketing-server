from fastapi.testclient import TestClient
import pytest

from api.server import app
from ticketing.telemetry import live_coa_monitor


@pytest.fixture()
def rail_client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_rail.db"
    monkeypatch.setenv("RAIL_DB_PATH", str(db_file))
    live_coa_monitor.reset()
    with TestClient(app) as client:
        yield client


def test_stations_trains_and_seatmap(rail_client):
    st = rail_client.get("/api/rail/stations")
    assert st.status_code == 200
    codes = {s["code"] for s in st.json()["stations"]}
    assert {"MMCT", "NDLS", "SBC", "DVG"}.issubset(codes)

    tr = rail_client.get("/api/rail/trains?source_code=MMCT&dest_code=NDLS&journey_date=2026-12-15&quota=GENERAL")
    assert tr.status_code == 200
    trains = tr.json()["trains"]
    assert any(t["train_no"] == "12951" for t in trains)
    assert tr.json()["coa_telemetry"]["total_portal_events"] >= 1

    sm = rail_client.get("/api/rail/seat-map?train_no=12951&journey_date=2026-12-15&class_code=3A")
    assert sm.status_code == 200
    coaches = sm.json()["coaches"]
    assert len(coaches) == 3
    assert coaches[0]["available_count"] > 0


def test_atomic_seat_hold_conflict_and_release(rail_client):
    sm = rail_client.get("/api/rail/seat-map?train_no=12951&journey_date=2026-12-16&class_code=3A").json()
    avail = next(b for b in sm["coaches"][0]["berths"] if b["status"] == "AVAILABLE")
    seat = {"coach": avail["coach"], "berth_no": avail["berth_no"]}

    h1 = rail_client.post(
        "/api/rail/hold",
        json={"train_no": "12951", "journey_date": "2026-12-16", "class_code": "3A", "seats": [seat]},
    )
    assert h1.status_code == 200
    token = h1.json()["hold_token"]

    # Second concurrent user trying to hold same seat gets 409 Conflict
    h2 = rail_client.post(
        "/api/rail/hold",
        json={"train_no": "12951", "journey_date": "2026-12-16", "class_code": "3A", "seats": [seat]},
    )
    assert h2.status_code == 409
    assert h2.json()["error"] == "SEAT_UNAVAILABLE"

    # Releasing hold makes it available again
    rel = rail_client.post("/api/rail/release-hold", json={"hold_token": token})
    assert rel.status_code == 200
    assert rel.json()["released"] == 1

    h3 = rail_client.post(
        "/api/rail/hold",
        json={"train_no": "12951", "journey_date": "2026-12-16", "class_code": "3A", "seats": [seat]},
    )
    assert h3.status_code == 200


def test_end_to_end_booking_payment_retry_and_cancellation(rail_client):
    jdate = "2026-12-18"
    sm = rail_client.get(f"/api/rail/seat-map?train_no=12725&journey_date={jdate}&class_code=CC").json()
    avail_seats = [b for b in sm["coaches"][0]["berths"] if b["status"] == "AVAILABLE"][:2]
    assert len(avail_seats) == 2

    quote = rail_client.post(
        "/api/rail/quote",
        json={"train_no": "12725", "class_code": "CC", "quota": "GENERAL", "passengers_count": 2},
    )
    assert quote.status_code == 200
    assert quote.json()["total_payable"] > 0

    hold = rail_client.post(
        "/api/rail/hold",
        json={
            "train_no": "12725",
            "journey_date": jdate,
            "class_code": "CC",
            "seats": [{"coach": s["coach"], "berth_no": s["berth_no"]} for s in avail_seats],
        },
    ).json()

    base_payload = {
        "hold_token": hold["hold_token"],
        "train_no": "12725",
        "journey_date": jdate,
        "class_code": "CC",
        "quota": "GENERAL",
        "passengers": [
            {"name": "Aarav Sharma", "age": 26, "gender": "M"},
            {"name": "Ananya Rao", "age": 24, "gender": "F"},
        ],
        "contact_email": "test@rail.in",
        "contact_phone": "9876543210",
        "payment_method": "UPI",
        "payment_details": {"upi_id": "invalid_upi"},
    }

    # Invalid UPI rejected cleanly
    bad_upi = rail_client.post("/api/rail/book-and-pay", json=base_payload)
    assert bad_upi.status_code == 400
    assert bad_upi.json()["error"] == "INVALID_UPI_ID"

    # Simulated gateway timeout keeps seat hold alive for retry
    base_payload["payment_details"] = {"upi_id": "ruthwin@okaxis"}
    base_payload["simulate_gateway_failure"] = True
    failed_pay = rail_client.post("/api/rail/book-and-pay", json=base_payload)
    assert failed_pay.status_code == 402
    assert failed_pay.json()["error"] == "PAYMENT_DECLINED"

    # Retry succeeds and issues 10-digit PNR
    base_payload["simulate_gateway_failure"] = False
    ok = rail_client.post("/api/rail/book-and-pay", json=base_payload)
    assert ok.status_code == 200
    ticket = ok.json()
    pnr = ticket["booking"]["pnr"]
    assert len(pnr) == 10
    assert ticket["booking"]["status"] == "CONFIRMED"
    assert len(ticket["passengers"]) == 2
    assert ticket["payments"][0]["status"] == "SUCCESS"
    assert ticket["coa_telemetry"]["dma_cycles_saved_total"] > 0

    # Verify PNR lookup & bookings list
    pnr_res = rail_client.get(f"/api/rail/pnr/{pnr}")
    assert pnr_res.status_code == 200
    assert pnr_res.json()["booking"]["pnr"] == pnr

    lst = rail_client.get("/api/rail/bookings")
    assert lst.status_code == 200
    assert any(b["pnr"] == pnr for b in lst.json()["bookings"])

    # Partial cancellation of 1 passenger -> PARTIAL_CANCELLED + refund
    first_pax_id = ticket["passengers"][0]["id"]
    p_cancel = rail_client.post(
        "/api/rail/cancel",
        json={"pnr": pnr, "passenger_ids": [first_pax_id], "hours_before_departure": 24},
    )
    assert p_cancel.status_code == 200
    assert p_cancel.json()["booking"]["status"] == "PARTIAL_CANCELLED"
    assert p_cancel.json()["refund_issued_now"] > 0

    # Full remaining cancellation -> CANCELLED and seats freed
    f_cancel = rail_client.post("/api/rail/cancel", json={"pnr": pnr, "hours_before_departure": 24})
    assert f_cancel.status_code == 200
    assert f_cancel.json()["booking"]["status"] == "CANCELLED"

    # Verify live telemetry endpoint works
    tel = rail_client.get("/api/live-telemetry")
    assert tel.status_code == 200
    assert tel.json()["total_portal_events"] >= 4
