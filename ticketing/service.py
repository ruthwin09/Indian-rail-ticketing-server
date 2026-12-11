"""Production Indian Railway Ticketing, Seat-Locking, Payment, and Refund Service."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import random
import re
import uuid

from simulator.exceptions import SimulatorError
from simulator.ieee754 import RAIL_CLASSES, calculate_rail_fare_ieee754
from ticketing.database import ensure_inventory_seeded, get_db, init_db
from ticketing.telemetry import live_coa_monitor

VALID_QUOTAS = ("GENERAL", "TATKAL", "LADIES", "SENIOR_CITIZEN")
VALID_BANKS = ("SBI", "HDFC", "ICICI", "AXIS", "KOTAK")
VALID_PAYMENT_METHODS = ("UPI", "CARD", "NETBANKING", "EWALLET")


class TicketingError(SimulatorError):
    """Base error for ticketing domain violations."""

    def __init__(self, message: str, code: str = "TICKETING_ERROR", status_code: int = 400):
        super().__init__(message, code=code)
        self.status_code = status_code


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now_utc().isoformat()


def _purge_expired_holds(conn) -> None:
    now_iso = _now_iso()
    conn.execute(
        """
        UPDATE seat_inventory
        SET status = 'AVAILABLE', hold_token = NULL, hold_expires_at = NULL
        WHERE status = 'HELD' AND hold_expires_at IS NOT NULL AND hold_expires_at < ?
        """,
        (now_iso,),
    )


def _compute_convenience_fee(class_code: str) -> float:
    return 35.40 if class_code in ("1A", "2A", "3A", "CC", "EC") else 17.70


def _train_hash_offset(train_no: str) -> int:
    return (int(hashlib.md5(train_no.encode()).hexdigest()[:4], 16) % 16) * 512


def list_stations(db_path: Path | None = None) -> list[dict]:
    init_db(db_path)
    with get_db(db_path) as conn:
        rows = conn.execute("SELECT code, name, city, zone FROM stations ORDER BY city, code").fetchall()
        return [dict(r) for r in rows]


def search_trains(
    source_code: str = "ALL",
    dest_code: str = "ALL",
    journey_date: str | None = None,
    quota: str = "GENERAL",
    class_code: str | None = None,
    db_path: Path | None = None,
) -> dict:
    init_db(db_path)
    if quota not in VALID_QUOTAS:
        raise TicketingError(f"Unsupported quota '{quota}'.", code="INVALID_QUOTA")

    j_date = journey_date or (_now_utc() + timedelta(days=1)).strftime("%Y-%m-%d")
    src = source_code.strip().upper() if source_code else "ALL"
    dst = dest_code.strip().upper() if dest_code else "ALL"

    with get_db(db_path) as conn:
        _purge_expired_holds(conn)

        query = """
            SELECT t.*, s1.name AS source_name, s1.city AS source_city,
                   s2.name AS dest_name, s2.city AS dest_city
            FROM trains t
            JOIN stations s1 ON t.source_code = s1.code
            JOIN stations s2 ON t.dest_code = s2.code
            WHERE 1=1
        """
        params: list[str] = []
        if src != "ALL":
            query += " AND t.source_code = ?"
            params.append(src)
        if dst != "ALL":
            query += " AND t.dest_code = ?"
            params.append(dst)
        query += " ORDER BY t.departure_time"

        train_rows = conn.execute(query, params).fetchall()
        results = []
        offsets_probed = []

        for tr in train_rows:
            cls_rows = conn.execute(
                "SELECT class_code, base_fare, coach_codes FROM train_classes WHERE train_no = ?",
                (tr["train_no"],),
            ).fetchall()

            classes_out = []
            for cr in cls_rows:
                if class_code and class_code != "ALL" and cr["class_code"] != class_code:
                    continue
                coaches = cr["coach_codes"].split(",")
                ensure_inventory_seeded(conn, tr["train_no"], j_date, cr["class_code"], coaches)

                counts = conn.execute(
                    """
                    SELECT
                      SUM(CASE WHEN status = 'AVAILABLE' THEN 1 ELSE 0 END) AS available_seats,
                      COUNT(*) AS total_seats
                    FROM seat_inventory
                    WHERE train_no = ? AND journey_date = ? AND class_code = ?
                    """,
                    (tr["train_no"], j_date, cr["class_code"]),
                ).fetchone()

                fare_quote = calculate_rail_fare_ieee754(
                    base_fare=cr["base_fare"],
                    train_class=cr["class_code"],
                    passengers=1,
                    is_tatkal=(quota == "TATKAL"),
                    convenience_fee=_compute_convenience_fee(cr["class_code"]),
                    cancellation_hours_before=None,
                )
                classes_out.append(
                    {
                        "class_code": cr["class_code"],
                        "class_label": RAIL_CLASSES[cr["class_code"]]["name"],
                        "coaches": coaches,
                        "base_fare": cr["base_fare"],
                        "total_fare_1pax": round(fare_quote["primary"]["exact_decimal"]["total_fare"], 2),
                        "available_seats": counts["available_seats"] or 0,
                        "total_seats": counts["total_seats"] or 0,
                    }
                )

            if not classes_out:
                continue

            offsets_probed.extend([_train_hash_offset(tr["train_no"]) + i * 4 for i in range(4)])
            hours, mins = divmod(tr["duration_mins"], 60)
            results.append(
                {
                    "train_no": tr["train_no"],
                    "name": tr["name"],
                    "train_type": tr["train_type"],
                    "source_code": tr["source_code"],
                    "source_name": tr["source_name"],
                    "dest_code": tr["dest_code"],
                    "dest_name": tr["dest_name"],
                    "departure_time": tr["departure_time"],
                    "arrival_time": tr["arrival_time"],
                    "duration_label": f"{hours}h {mins:02d}m",
                    "distance_km": tr["distance_km"],
                    "running_days": tr["running_days"].split(","),
                    "has_pantry": bool(tr["has_pantry"]),
                    "journey_date": j_date,
                    "quota": quota,
                    "classes": classes_out,
                }
            )

    telemetry = live_coa_monitor.record_access_burst(
        action="SEARCH_TRAINS",
        segment="hot_train",
        offsets=offsets_probed or [0, 4, 8],
        op="R",
        detail=f"{src}->{dst} ({len(results)} trains)",
    )
    return {"journey_date": j_date, "quota": quota, "trains": results, "coa_telemetry": telemetry}


def get_coach_seat_map(
    train_no: str,
    journey_date: str,
    class_code: str,
    db_path: Path | None = None,
) -> dict:
    init_db(db_path)
    with get_db(db_path) as conn:
        _purge_expired_holds(conn)
        tr = conn.execute("SELECT * FROM trains WHERE train_no = ?", (train_no,)).fetchone()
        if not tr:
            raise TicketingError(f"Train '{train_no}' not found.", code="TRAIN_NOT_FOUND", status_code=404)

        cls_row = conn.execute(
            "SELECT * FROM train_classes WHERE train_no = ? AND class_code = ?",
            (train_no, class_code),
        ).fetchone()
        if not cls_row:
            raise TicketingError(
                f"Class '{class_code}' not available on train {train_no}.",
                code="CLASS_NOT_FOUND",
                status_code=404,
            )

        coaches = cls_row["coach_codes"].split(",")
        ensure_inventory_seeded(conn, train_no, journey_date, class_code, coaches)

        rows = conn.execute(
            """
            SELECT coach, berth_no, berth_type, status
            FROM seat_inventory
            WHERE train_no = ? AND journey_date = ? AND class_code = ?
            ORDER BY coach, berth_no
            """,
            (train_no, journey_date, class_code),
        ).fetchall()

    coaches_map: dict[str, list[dict]] = {c: [] for c in coaches}
    for r in rows:
        coaches_map.setdefault(r["coach"], []).append(
            {
                "coach": r["coach"],
                "berth_no": r["berth_no"],
                "berth_type": r["berth_type"],
                "status": r["status"],
            }
        )

    coach_list = [
        {
            "coach": c,
            "available_count": sum(1 for b in berths if b["status"] == "AVAILABLE"),
            "total_count": len(berths),
            "berths": berths,
        }
        for c, berths in coaches_map.items()
    ]

    # Contiguous seat-map scan simulates spatial locality in L1/L2 cache
    base_off = _train_hash_offset(train_no) * 4
    scan_offsets = [base_off + i * 4 for i in range(min(32, len(rows)))]
    telemetry = live_coa_monitor.record_access_burst(
        action="LOAD_SEATMAP",
        segment="seat_map",
        offsets=scan_offsets,
        op="R",
        detail=f"Train {train_no} {class_code} ({len(rows)} berths)",
    )

    return {
        "train_no": train_no,
        "train_name": tr["name"],
        "journey_date": journey_date,
        "class_code": class_code,
        "base_fare": cls_row["base_fare"],
        "coaches": coach_list,
        "coa_telemetry": telemetry,
    }


def quote_fare(
    train_no: str,
    class_code: str,
    quota: str = "GENERAL",
    passengers_count: int = 1,
    insurance_opted: bool = True,
    db_path: Path | None = None,
) -> dict:
    init_db(db_path)
    if not (1 <= passengers_count <= 6):
        raise TicketingError("passengers_count must be between 1 and 6.", code="INVALID_PAX_COUNT")
    if quota not in VALID_QUOTAS:
        raise TicketingError(f"Unsupported quota '{quota}'.", code="INVALID_QUOTA")

    with get_db(db_path) as conn:
        cls_row = conn.execute(
            "SELECT base_fare FROM train_classes WHERE train_no = ? AND class_code = ?",
            (train_no, class_code),
        ).fetchone()
        if not cls_row:
            raise TicketingError("Train/Class combination not found.", code="NOT_FOUND", status_code=404)

    conv_fee = _compute_convenience_fee(class_code)
    insurance_fee = round(0.45 * passengers_count, 2) if insurance_opted else 0.0

    fp_res = calculate_rail_fare_ieee754(
        base_fare=cls_row["base_fare"],
        train_class=class_code,
        passengers=passengers_count,
        is_tatkal=(quota == "TATKAL"),
        convenience_fee=conv_fee,
        cancellation_hours_before=None,
    )
    exact = fp_res["primary"]["exact_decimal"]
    total_payable = round(exact["total_fare"] + insurance_fee, 2)

    return {
        "train_no": train_no,
        "class_code": class_code,
        "quota": quota,
        "passengers_count": passengers_count,
        "unit_base_fare": cls_row["base_fare"],
        "base_fare_total": round(exact["ticket_base"], 2),
        "tatkal_surcharge": round(exact["tatkal_surcharge"], 2),
        "gst_amount": round(exact["gst"], 2),
        "convenience_fee": conv_fee,
        "insurance_fee": insurance_fee,
        "total_payable": total_payable,
        "fp32_hex": fp_res["primary"]["components"]["total_fare_fp32"]["hex_str"],
        "rounding_drift_inr": fp_res["primary"]["rounding_error"]["total_abs_error_inr"],
        "alu_cycles": fp_res["primary"]["alu_cycles"],
    }


def hold_seats(
    train_no: str,
    journey_date: str,
    class_code: str,
    seats: list[dict],
    hold_ttl_seconds: int = 300,
    db_path: Path | None = None,
) -> dict:
    """Atomically lock 1..6 berths for checkout/payment."""
    init_db(db_path)
    if not seats or len(seats) > 6:
        raise TicketingError("Select between 1 and 6 seats to hold.", code="INVALID_SEAT_SELECTION")

    hold_token = f"HOLD-{uuid.uuid4().hex[:12].upper()}"
    expires_at = (_now_utc() + timedelta(seconds=hold_ttl_seconds)).isoformat()

    with get_db(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            _purge_expired_holds(conn)
            cls_row = conn.execute(
                "SELECT coach_codes FROM train_classes WHERE train_no = ? AND class_code = ?",
                (train_no, class_code),
            ).fetchone()
            if not cls_row:
                raise TicketingError("Invalid train or class.", code="NOT_FOUND", status_code=404)
            ensure_inventory_seeded(conn, train_no, journey_date, class_code, cls_row["coach_codes"].split(","))

            locked_seats = []
            for s in seats:
                coach = str(s["coach"])
                berth_no = int(s["berth_no"])
                row = conn.execute(
                    """
                    SELECT id, berth_type, status FROM seat_inventory
                    WHERE train_no = ? AND journey_date = ? AND class_code = ? AND coach = ? AND berth_no = ?
                    """,
                    (train_no, journey_date, class_code, coach, berth_no),
                ).fetchone()
                if not row:
                    raise TicketingError(f"Seat {coach}-{berth_no} does not exist.", code="SEAT_NOT_FOUND", status_code=404)
                if row["status"] != "AVAILABLE":
                    raise TicketingError(
                        f"Seat {coach}-{berth_no} is currently {row['status']}. Please choose another berth.",
                        code="SEAT_UNAVAILABLE",
                        status_code=409,
                    )
                conn.execute(
                    """
                    UPDATE seat_inventory
                    SET status = 'HELD', hold_token = ?, hold_expires_at = ?
                    WHERE id = ?
                    """,
                    (hold_token, expires_at, row["id"]),
                )
                locked_seats.append({"coach": coach, "berth_no": berth_no, "berth_type": row["berth_type"]})

            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

    telemetry = live_coa_monitor.record_access_burst(
        action="HOLD_BERTHS",
        segment="seat_map",
        offsets=[_train_hash_offset(train_no) + s["berth_no"] * 4 for s in locked_seats],
        op="W",
        detail=f"Locked {len(locked_seats)} seats ({hold_token})",
    )
    return {
        "hold_token": hold_token,
        "expires_at": expires_at,
        "ttl_seconds": hold_ttl_seconds,
        "seats": locked_seats,
        "coa_telemetry": telemetry,
    }


def release_hold(hold_token: str, db_path: Path | None = None) -> dict:
    init_db(db_path)
    with get_db(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE seat_inventory
            SET status = 'AVAILABLE', hold_token = NULL, hold_expires_at = NULL
            WHERE hold_token = ? AND status = 'HELD'
            """,
            (hold_token,),
        )
        return {"released": cur.rowcount}


def _validate_and_mask_payment(method: str, details: dict) -> str:
    if method not in VALID_PAYMENT_METHODS:
        raise TicketingError(f"Unsupported payment method '{method}'.", code="INVALID_PAYMENT_METHOD")

    if method == "UPI":
        upi_id = str(details.get("upi_id", "")).strip()
        if not re.match(r"^[a-zA-Z0-9._-]{2,}@[a-zA-Z0-9]{2,}$", upi_id):
            raise TicketingError("Enter a valid UPI ID (e.g. name@okaxis).", code="INVALID_UPI_ID")
        return upi_id

    if method == "CARD":
        raw_num = re.sub(r"[\s-]+", "", str(details.get("card_number", "")))
        if not raw_num.isdigit() or not (13 <= len(raw_num) <= 19):
            raise TicketingError("Card number must be 13–19 digits.", code="INVALID_CARD_NUMBER")
        exp = str(details.get("expiry", "")).strip()
        if not re.match(r"^(0[1-9]|1[0-2])/\d{2}$", exp):
            raise TicketingError("Expiry must be in MM/YY format.", code="INVALID_CARD_EXPIRY")
        cvv = str(details.get("cvv", "")).strip()
        if not cvv.isdigit() or len(cvv) not in (3, 4):
            raise TicketingError("CVV must be 3 or 4 digits.", code="INVALID_CVV")
        return f"Card **** {raw_num[-4:]}"

    if method == "NETBANKING":
        bank = str(details.get("bank_code", "")).strip().upper()
        if bank not in VALID_BANKS:
            raise TicketingError(f"Select a supported bank ({', '.join(VALID_BANKS)}).", code="INVALID_BANK")
        return f"{bank} NetBanking"

    wallet_id = str(details.get("wallet_id", "IRCTC-eWallet")).strip()
    if len(wallet_id) < 3:
        raise TicketingError("Invalid eWallet ID.", code="INVALID_WALLET")
    return f"eWallet ({wallet_id})"


def _generate_pnr(conn) -> str:
    rng = random.SystemRandom()
    for _ in range(10):
        pnr = str(rng.choice([4, 6, 8])) + "".join(str(rng.randint(0, 9)) for _ in range(9))
        exists = conn.execute("SELECT 1 FROM bookings WHERE pnr = ?", (pnr,)).fetchone()
        if not exists:
            return pnr
    return str(int(_now_utc().timestamp()))[-10:]


def confirm_booking_and_pay(
    hold_token: str,
    train_no: str,
    journey_date: str,
    class_code: str,
    quota: str,
    passengers: list[dict],
    contact_email: str,
    contact_phone: str,
    payment_method: str,
    payment_details: dict,
    insurance_opted: bool = True,
    simulate_gateway_failure: bool = False,
    db_path: Path | None = None,
) -> dict:
    """Validate payment, convert held seats to BOOKED, issue PNR, and persist via DMA model."""
    init_db(db_path)
    if not passengers or len(passengers) > 6:
        raise TicketingError("Provide 1–6 passengers.", code="INVALID_PASSENGERS")
    if "@" not in contact_email:
        raise TicketingError("Provide a valid contact email.", code="INVALID_EMAIL")
    if not re.match(r"^\+?\d{10,13}$", re.sub(r"[\s-]+", "", contact_phone)):
        raise TicketingError("Provide a valid 10-digit mobile number.", code="INVALID_PHONE")

    masked_instrument = _validate_and_mask_payment(payment_method, payment_details)

    if simulate_gateway_failure:
        raise TicketingError(
            "Payment gateway declined transaction (simulated bank timeout). Your seats remain held—please retry.",
            code="PAYMENT_DECLINED",
            status_code=402,
        )

    conv_fee = _compute_convenience_fee(class_code)
    insurance_fee = round(0.45 * len(passengers), 2) if insurance_opted else 0.0

    with get_db(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            _purge_expired_holds(conn)
            held_rows = conn.execute(
                """
                SELECT * FROM seat_inventory
                WHERE hold_token = ? AND status = 'HELD'
                  AND train_no = ? AND journey_date = ? AND class_code = ?
                ORDER BY id
                """,
                (hold_token, train_no, journey_date, class_code),
            ).fetchall()

            if len(held_rows) != len(passengers):
                raise TicketingError(
                    "Seat lock expired or passenger count does not match locked seats. Please re-select berths.",
                    code="HOLD_EXPIRED_OR_MISMATCH",
                    status_code=409,
                )

            tr = conn.execute("SELECT * FROM trains WHERE train_no = ?", (train_no,)).fetchone()
            cls_row = conn.execute(
                "SELECT base_fare FROM train_classes WHERE train_no = ? AND class_code = ?",
                (train_no, class_code),
            ).fetchone()
            if not tr or not cls_row:
                raise TicketingError("Train or class metadata missing.", code="NOT_FOUND", status_code=404)

            fp_res = calculate_rail_fare_ieee754(
                base_fare=cls_row["base_fare"],
                train_class=class_code,
                passengers=len(passengers),
                is_tatkal=(quota == "TATKAL"),
                convenience_fee=conv_fee,
                cancellation_hours_before=None,
            )
            exact = fp_res["primary"]["exact_decimal"]
            total_paid = round(exact["total_fare"] + insurance_fee, 2)
            fp32_hex = fp_res["primary"]["components"]["total_fare_fp32"]["hex_str"]
            drift = fp_res["primary"]["rounding_error"]["total_abs_error_inr"]

            pnr = _generate_pnr(conn)
            now_iso = _now_iso()

            conn.execute(
                """
                INSERT INTO bookings (
                    pnr, train_no, journey_date, source_code, dest_code, class_code, quota, status,
                    contact_email, contact_phone, base_fare_total, tatkal_surcharge, gst_amount,
                    convenience_fee, insurance_fee, total_paid, refund_amount, fp32_hex,
                    rounding_drift_inr, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'CONFIRMED', ?, ?, ?, ?, ?, ?, ?, ?, 0.0, ?, ?, ?)
                """,
                (
                    pnr,
                    train_no,
                    journey_date,
                    tr["source_code"],
                    tr["dest_code"],
                    class_code,
                    quota,
                    contact_email,
                    contact_phone,
                    round(exact["ticket_base"], 2),
                    round(exact["tatkal_surcharge"], 2),
                    round(exact["gst"], 2),
                    conv_fee,
                    insurance_fee,
                    total_paid,
                    fp32_hex,
                    drift,
                    now_iso,
                ),
            )

            for pax, seat_row in zip(passengers, held_rows):
                name = str(pax.get("name", "")).strip()
                age = int(pax.get("age", 25))
                if not name or not (1 <= age <= 120):
                    raise TicketingError("Each passenger needs a valid name and age (1–120).", code="INVALID_PASSENGER")
                conn.execute(
                    """
                    UPDATE seat_inventory
                    SET status = 'BOOKED', hold_token = NULL, hold_expires_at = NULL, pnr = ?
                    WHERE id = ?
                    """,
                    (pnr, seat_row["id"]),
                )
                conn.execute(
                    """
                    INSERT INTO booking_passengers (
                        pnr, passenger_name, age, gender, berth_pref, meal_pref,
                        coach, berth_no, berth_type, booking_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'CNF')
                    """,
                    (
                        pnr,
                        name,
                        age,
                        str(pax.get("gender", "M")),
                        str(pax.get("berth_pref", "No Pref")),
                        str(pax.get("meal_pref", "None")),
                        seat_row["coach"],
                        seat_row["berth_no"],
                        seat_row["berth_type"],
                    ),
                )

            tx_id = f"IRTX{uuid.uuid4().hex[:10].upper()}"
            gw_ref = f"GW{random.SystemRandom().randint(10000000, 99999999)}"
            conn.execute(
                """
                INSERT INTO payments (
                    tx_id, pnr, tx_type, method, masked_instrument, amount, status, gateway_ref, created_at
                ) VALUES (?, ?, 'PAYMENT', ?, ?, ?, 'SUCCESS', ?, ?)
                """,
                (tx_id, pnr, payment_method, masked_instrument, total_paid, gw_ref, now_iso),
            )

            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

    telemetry = live_coa_monitor.record_access_burst(
        action="PAYMENT_COMMIT",
        segment="booking_tx",
        offsets=[_train_hash_offset(train_no) + i * 4 for i in range(6 + len(passengers))],
        op="W",
        dma_bytes=2048,
        fp32_cycles=fp_res["primary"]["alu_cycles"],
        detail=f"PNR {pnr} ₹{total_paid:.2f} via {payment_method}",
    )

    ticket = get_booking_by_pnr(pnr, db_path=db_path, record_telemetry=False)
    ticket["coa_telemetry"] = telemetry
    return ticket


def get_booking_by_pnr(
    pnr: str,
    db_path: Path | None = None,
    record_telemetry: bool = True,
) -> dict:
    init_db(db_path)
    clean_pnr = pnr.strip()
    with get_db(db_path) as conn:
        b = conn.execute(
            """
            SELECT b.*, t.name AS train_name, t.departure_time, t.arrival_time, t.duration_mins,
                   s1.name AS source_name, s2.name AS dest_name
            FROM bookings b
            JOIN trains t ON b.train_no = t.train_no
            JOIN stations s1 ON b.source_code = s1.code
            JOIN stations s2 ON b.dest_code = s2.code
            WHERE b.pnr = ?
            """,
            (clean_pnr,),
        ).fetchone()
        if not b:
            raise TicketingError(f"PNR '{clean_pnr}' not found.", code="PNR_NOT_FOUND", status_code=404)

        pax_rows = conn.execute(
            "SELECT * FROM booking_passengers WHERE pnr = ? ORDER BY id",
            (clean_pnr,),
        ).fetchall()
        pay_rows = conn.execute(
            "SELECT * FROM payments WHERE pnr = ? ORDER BY created_at DESC",
            (clean_pnr,),
        ).fetchall()

    res = {
        "booking": dict(b),
        "passengers": [dict(p) for p in pax_rows],
        "payments": [dict(p) for p in pay_rows],
    }
    if record_telemetry:
        pnr_off = (int(clean_pnr[-4:]) % 64) * 64 if clean_pnr.isdigit() else 0
        res["coa_telemetry"] = live_coa_monitor.record_access_burst(
            action="PNR_ENQUIRY",
            segment="pnr_enquiry",
            offsets=[pnr_off, pnr_off + 4, pnr_off + 8],
            op="R",
            detail=f"PNR {clean_pnr} status lookup",
        )
    return res


def list_bookings(limit: int = 30, db_path: Path | None = None) -> list[dict]:
    init_db(db_path)
    with get_db(db_path) as conn:
        rows = conn.execute(
            """
            SELECT b.pnr, b.train_no, t.name AS train_name, b.journey_date,
                   b.source_code, b.dest_code, b.class_code, b.quota, b.status,
                   b.total_paid, b.refund_amount, b.created_at,
                   (SELECT COUNT(*) FROM booking_passengers bp WHERE bp.pnr = b.pnr AND bp.booking_status = 'CNF') AS active_pax,
                   (SELECT COUNT(*) FROM booking_passengers bp WHERE bp.pnr = b.pnr) AS total_pax
            FROM bookings b
            JOIN trains t ON b.train_no = t.train_no
            ORDER BY b.created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def cancel_booking(
    pnr: str,
    passenger_ids: list[int] | None = None,
    hours_before_departure: float = 24.0,
    db_path: Path | None = None,
) -> dict:
    """Cancel full ticket or selected passengers, release seats, and issue IEEE 754 refund."""
    init_db(db_path)
    clean_pnr = pnr.strip()

    with get_db(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            b = conn.execute("SELECT * FROM bookings WHERE pnr = ?", (clean_pnr,)).fetchone()
            if not b:
                raise TicketingError(f"PNR '{clean_pnr}' not found.", code="PNR_NOT_FOUND", status_code=404)
            if b["status"] == "CANCELLED":
                raise TicketingError("This ticket is already fully cancelled.", code="ALREADY_CANCELLED")

            active_pax = conn.execute(
                "SELECT * FROM booking_passengers WHERE pnr = ? AND booking_status = 'CNF'",
                (clean_pnr,),
            ).fetchall()
            if not active_pax:
                raise TicketingError("No active confirmed passengers remain to cancel.", code="NO_ACTIVE_PAX")

            if passenger_ids:
                id_set = set(passenger_ids)
                targets = [p for p in active_pax if p["id"] in id_set]
                if not targets:
                    raise TicketingError("Selected passengers are not active.", code="INVALID_PAX_SELECTION")
            else:
                targets = list(active_pax)

            cls_row = conn.execute(
                "SELECT base_fare FROM train_classes WHERE train_no = ? AND class_code = ?",
                (b["train_no"], b["class_code"]),
            ).fetchone()
            unit_base = cls_row["base_fare"] if cls_row else (b["base_fare_total"] / max(1, len(active_pax)))

            fp_refund = calculate_rail_fare_ieee754(
                base_fare=unit_base,
                train_class=b["class_code"],
                passengers=len(targets),
                is_tatkal=(b["quota"] == "TATKAL"),
                convenience_fee=0.0,
                cancellation_hours_before=hours_before_departure,
            )
            refund_amt = round(fp_refund["primary"]["exact_decimal"]["refund"], 2)

            for p in targets:
                conn.execute("UPDATE booking_passengers SET booking_status = 'CAN' WHERE id = ?", (p["id"],))
                conn.execute(
                    """
                    UPDATE seat_inventory
                    SET status = 'AVAILABLE', pnr = NULL, hold_token = NULL, hold_expires_at = NULL
                    WHERE train_no = ? AND journey_date = ? AND class_code = ? AND coach = ? AND berth_no = ?
                    """,
                    (b["train_no"], b["journey_date"], b["class_code"], p["coach"], p["berth_no"]),
                )

            remaining = len(active_pax) - len(targets)
            new_status = "CANCELLED" if remaining == 0 else "PARTIAL_CANCELLED"
            total_refund = round(b["refund_amount"] + refund_amt, 2)
            conn.execute(
                "UPDATE bookings SET status = ?, refund_amount = ? WHERE pnr = ?",
                (new_status, total_refund, clean_pnr),
            )

            tx_id = f"IRRF{uuid.uuid4().hex[:10].upper()}"
            conn.execute(
                """
                INSERT INTO payments (
                    tx_id, pnr, tx_type, method, masked_instrument, amount, status, gateway_ref, created_at
                ) VALUES (?, ?, 'REFUND', 'REFUND', 'Original Payment Source', ?, 'SUCCESS', ?, ?)
                """,
                (tx_id, clean_pnr, refund_amt, f"RF{random.SystemRandom().randint(100000, 999999)}", _now_iso()),
            )

            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

    telemetry = live_coa_monitor.record_access_burst(
        action="CANCEL_REFUND",
        segment="booking_tx",
        offsets=[_train_hash_offset(b["train_no"]) + i * 4 for i in range(4 + len(targets))],
        op="W",
        dma_bytes=1024,
        fp32_cycles=fp_refund["primary"]["alu_cycles"],
        detail=f"PNR {clean_pnr} cancelled {len(targets)} pax · Refund ₹{refund_amt:.2f}",
    )

    out = get_booking_by_pnr(clean_pnr, db_path=db_path, record_telemetry=False)
    out["refund_issued_now"] = refund_amt
    out["refund_rule"] = fp_refund["primary"]["refund_rule"]
    out["coa_telemetry"] = telemetry
    return out
