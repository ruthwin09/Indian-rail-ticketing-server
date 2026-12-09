"""SQLite persistence layer and realistic Indian Rail train/station/coach seed data."""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import sqlite3
from typing import Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "rail_ticketing.db"

STATIONS = [
    {"code": "NDLS", "name": "New Delhi", "city": "Delhi", "zone": "NR"},
    {"code": "MMCT", "name": "Mumbai Central", "city": "Mumbai", "zone": "WR"},
    {"code": "BPL", "name": "Rani Kamalapati (Bhopal)", "city": "Bhopal", "zone": "WCR"},
    {"code": "BSB", "name": "Varanasi Jn", "city": "Varanasi", "zone": "NR"},
    {"code": "MAS", "name": "MGR Chennai Central", "city": "Chennai", "zone": "SR"},
    {"code": "SBC", "name": "KSR Bengaluru", "city": "Bengaluru", "zone": "SWR"},
    {"code": "DVG", "name": "Davanagere", "city": "Davanagere", "zone": "SWR"},
    {"code": "UBL", "name": "SSS Hubballi Jn", "city": "Hubballi", "zone": "SWR"},
    {"code": "HWH", "name": "Howrah Jn", "city": "Kolkata", "zone": "ER"},
    {"code": "PUNE", "name": "Pune Jn", "city": "Pune", "zone": "CR"},
]

TRAINS_SEED = [
    {
        "train_no": "12951",
        "name": "Mumbai Tejas Rajdhani Express",
        "train_type": "Rajdhani",
        "source_code": "MMCT",
        "dest_code": "NDLS",
        "departure_time": "17:00",
        "arrival_time": "08:32",
        "duration_mins": 932,
        "distance_km": 1386,
        "running_days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
        "has_pantry": 1,
        "classes": [
            ("1A", 4755.0, ["H1"]),
            ("2A", 2890.0, ["A1", "A2"]),
            ("3A", 2050.0, ["B1", "B2", "B3"]),
        ],
    },
    {
        "train_no": "12002",
        "name": "Bhopal Shatabdi Express",
        "train_type": "Shatabdi",
        "source_code": "NDLS",
        "dest_code": "BPL",
        "departure_time": "06:00",
        "arrival_time": "14:25",
        "duration_mins": 505,
        "distance_km": 701,
        "running_days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
        "has_pantry": 1,
        "classes": [
            ("EC", 2485.0, ["E1"]),
            ("CC", 1420.0, ["C1", "C2", "C3"]),
        ],
    },
    {
        "train_no": "22436",
        "name": "New Delhi – Varanasi Vande Bharat",
        "train_type": "Vande Bharat",
        "source_code": "NDLS",
        "dest_code": "BSB",
        "departure_time": "06:00",
        "arrival_time": "14:00",
        "duration_mins": 480,
        "distance_km": 759,
        "running_days": "Mon,Tue,Wed,Fri,Sat,Sun",
        "has_pantry": 1,
        "classes": [
            ("EC", 3295.0, ["E1", "E2"]),
            ("CC", 1790.0, ["C1", "C2", "C3", "C4"]),
        ],
    },
    {
        "train_no": "12622",
        "name": "Tamil Nadu Superfast Express",
        "train_type": "Superfast",
        "source_code": "NDLS",
        "dest_code": "MAS",
        "departure_time": "21:05",
        "arrival_time": "06:15",
        "duration_mins": 1990,
        "distance_km": 2182,
        "running_days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
        "has_pantry": 1,
        "classes": [
            ("1A", 5210.0, ["H1"]),
            ("2A", 3120.0, ["A1", "A2"]),
            ("3A", 2165.0, ["B1", "B2"]),
            ("SL", 825.0, ["S1", "S2", "S3"]),
        ],
    },
    {
        "train_no": "12725",
        "name": "Siddhaganga Intercity Express",
        "train_type": "Intercity",
        "source_code": "SBC",
        "dest_code": "DVG",
        "departure_time": "12:45",
        "arrival_time": "18:10",
        "duration_mins": 325,
        "distance_km": 326,
        "running_days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
        "has_pantry": 0,
        "classes": [
            ("CC", 535.0, ["C1", "C2"]),
            ("SL", 245.0, ["S1", "S2"]),
        ],
    },
    {
        "train_no": "16589",
        "name": "Rani Chennamma Express",
        "train_type": "Mail/Express",
        "source_code": "SBC",
        "dest_code": "UBL",
        "departure_time": "23:00",
        "arrival_time": "06:45",
        "duration_mins": 465,
        "distance_km": 469,
        "running_days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
        "has_pantry": 0,
        "classes": [
            ("2A", 1185.0, ["A1"]),
            ("3A", 845.0, ["B1", "B2"]),
            ("SL", 315.0, ["S1", "S2", "S3"]),
        ],
    },
    {
        "train_no": "12260",
        "name": "Sealdah – New Delhi Duronto",
        "train_type": "Duronto",
        "source_code": "HWH",
        "dest_code": "NDLS",
        "departure_time": "18:35",
        "arrival_time": "11:00",
        "duration_mins": 985,
        "distance_km": 1449,
        "running_days": "Mon,Wed,Thu,Sat",
        "has_pantry": 1,
        "classes": [
            ("1A", 4890.0, ["H1"]),
            ("2A", 2950.0, ["A1", "A2"]),
            ("3A", 2090.0, ["B1", "B2", "B3"]),
        ],
    },
    {
        "train_no": "11077",
        "name": "Jhelum Express",
        "train_type": "Express",
        "source_code": "PUNE",
        "dest_code": "NDLS",
        "departure_time": "17:20",
        "arrival_time": "21:35",
        "duration_mins": 1695,
        "distance_km": 1599,
        "running_days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
        "has_pantry": 1,
        "classes": [
            ("2A", 2540.0, ["A1"]),
            ("3A", 1765.0, ["B1", "B2"]),
            ("SL", 665.0, ["S1", "S2", "S3"]),
        ],
    },
    {
        "train_no": "12952",
        "name": "New Delhi – Mumbai Rajdhani",
        "train_type": "Rajdhani",
        "source_code": "NDLS",
        "dest_code": "MMCT",
        "departure_time": "16:55",
        "arrival_time": "08:35",
        "duration_mins": 940,
        "distance_km": 1386,
        "running_days": "Mon,Tue,Wed,Thu,Fri,Sat,Sun",
        "has_pantry": 1,
        "classes": [
            ("1A", 4755.0, ["H1"]),
            ("2A", 2890.0, ["A1", "A2"]),
            ("3A", 2050.0, ["B1", "B2", "B3"]),
        ],
    },
    {
        "train_no": "12008",
        "name": "Mysuru – Chennai Shatabdi",
        "train_type": "Shatabdi",
        "source_code": "SBC",
        "dest_code": "MAS",
        "departure_time": "06:00",
        "arrival_time": "11:00",
        "duration_mins": 300,
        "distance_km": 362,
        "running_days": "Mon,Tue,Thu,Fri,Sat,Sun",
        "has_pantry": 1,
        "classes": [
            ("EC", 1680.0, ["E1"]),
            ("CC", 945.0, ["C1", "C2", "C3"]),
        ],
    },
]

BERTH_LAYOUTS = {
    "SL": (32, ["LB", "MB", "UB", "LB", "MB", "UB", "SL", "SU"]),
    "3A": (32, ["LB", "MB", "UB", "LB", "MB", "UB", "SL", "SU"]),
    "2A": (24, ["LB", "UB", "LB", "UB", "SL", "SU"]),
    "1A": (16, ["LB", "UB", "LB", "UB"]),
    "CC": (30, ["WS", "MS", "AS", "AS", "WS"]),
    "EC": (24, ["WS", "AS", "AS", "WS"]),
}


def get_db_path() -> Path:
    env_path = os.environ.get("RAIL_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def get_db(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = _connect(db_path)
    try:
        yield conn
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Create schema and seed stations & trains idempotently."""
    with get_db(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS stations (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                city TEXT NOT NULL,
                zone TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS trains (
                train_no TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                train_type TEXT NOT NULL,
                source_code TEXT NOT NULL REFERENCES stations(code),
                dest_code TEXT NOT NULL REFERENCES stations(code),
                departure_time TEXT NOT NULL,
                arrival_time TEXT NOT NULL,
                duration_mins INTEGER NOT NULL,
                distance_km INTEGER NOT NULL,
                running_days TEXT NOT NULL,
                has_pantry INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS train_classes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                train_no TEXT NOT NULL REFERENCES trains(train_no) ON DELETE CASCADE,
                class_code TEXT NOT NULL,
                base_fare REAL NOT NULL,
                coach_codes TEXT NOT NULL,
                UNIQUE(train_no, class_code)
            );

            CREATE TABLE IF NOT EXISTS seat_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                train_no TEXT NOT NULL,
                journey_date TEXT NOT NULL,
                class_code TEXT NOT NULL,
                coach TEXT NOT NULL,
                berth_no INTEGER NOT NULL,
                berth_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'AVAILABLE', -- AVAILABLE, HELD, BOOKED
                hold_token TEXT,
                hold_expires_at TEXT,
                pnr TEXT,
                UNIQUE(train_no, journey_date, class_code, coach, berth_no)
            );

            CREATE INDEX IF NOT EXISTS idx_seat_lookup
                ON seat_inventory(train_no, journey_date, class_code, status);

            CREATE TABLE IF NOT EXISTS bookings (
                pnr TEXT PRIMARY KEY,
                train_no TEXT NOT NULL REFERENCES trains(train_no),
                journey_date TEXT NOT NULL,
                source_code TEXT NOT NULL,
                dest_code TEXT NOT NULL,
                class_code TEXT NOT NULL,
                quota TEXT NOT NULL,
                status TEXT NOT NULL, -- CONFIRMED, PARTIAL_CANCELLED, CANCELLED
                contact_email TEXT NOT NULL,
                contact_phone TEXT NOT NULL,
                base_fare_total REAL NOT NULL,
                tatkal_surcharge REAL NOT NULL,
                gst_amount REAL NOT NULL,
                convenience_fee REAL NOT NULL,
                insurance_fee REAL NOT NULL,
                total_paid REAL NOT NULL,
                refund_amount REAL NOT NULL DEFAULT 0.0,
                fp32_hex TEXT NOT NULL,
                rounding_drift_inr REAL NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS booking_passengers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pnr TEXT NOT NULL REFERENCES bookings(pnr) ON DELETE CASCADE,
                passenger_name TEXT NOT NULL,
                age INTEGER NOT NULL,
                gender TEXT NOT NULL,
                berth_pref TEXT NOT NULL,
                meal_pref TEXT NOT NULL DEFAULT 'None',
                coach TEXT NOT NULL,
                berth_no INTEGER NOT NULL,
                berth_type TEXT NOT NULL,
                booking_status TEXT NOT NULL DEFAULT 'CNF' -- CNF, CAN
            );

            CREATE TABLE IF NOT EXISTS payments (
                tx_id TEXT PRIMARY KEY,
                pnr TEXT NOT NULL REFERENCES bookings(pnr) ON DELETE CASCADE,
                tx_type TEXT NOT NULL, -- PAYMENT, REFUND
                method TEXT NOT NULL,  -- UPI, CARD, NETBANKING, EWALLET, REFUND
                masked_instrument TEXT NOT NULL,
                amount REAL NOT NULL,
                status TEXT NOT NULL,  -- SUCCESS, FAILED
                gateway_ref TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )

        # Seed stations
        for st in STATIONS:
            conn.execute(
                """
                INSERT OR IGNORE INTO stations (code, name, city, zone)
                VALUES (?, ?, ?, ?)
                """,
                (st["code"], st["name"], st["city"], st["zone"]),
            )

        # Seed trains & classes
        for tr in TRAINS_SEED:
            conn.execute(
                """
                INSERT OR IGNORE INTO trains
                (train_no, name, train_type, source_code, dest_code, departure_time, arrival_time, duration_mins, distance_km, running_days, has_pantry)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tr["train_no"],
                    tr["name"],
                    tr["train_type"],
                    tr["source_code"],
                    tr["dest_code"],
                    tr["departure_time"],
                    tr["arrival_time"],
                    tr["duration_mins"],
                    tr["distance_km"],
                    tr["running_days"],
                    tr["has_pantry"],
                ),
            )
            for cls_code, fare, coaches in tr["classes"]:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO train_classes (train_no, class_code, base_fare, coach_codes)
                    VALUES (?, ?, ?, ?)
                    """,
                    (tr["train_no"], cls_code, fare, ",".join(coaches)),
                )


def ensure_inventory_seeded(
    conn: sqlite3.Connection,
    train_no: str,
    journey_date: str,
    class_code: str,
    coaches: list[str],
) -> None:
    """Lazily materialize realistic coach/berth inventory for a train + date + class."""
    row = conn.execute(
        """
        SELECT COUNT(*) AS cnt FROM seat_inventory
        WHERE train_no = ? AND journey_date = ? AND class_code = ?
        """,
        (train_no, journey_date, class_code),
    ).fetchone()
    if row and row["cnt"] > 0:
        return

    total_berths, pattern = BERTH_LAYOUTS.get(class_code, (24, ["LB", "MB", "UB", "SL"]))
    rows_to_insert = []
    for coach in coaches:
        for b_no in range(1, total_berths + 1):
            b_type = pattern[(b_no - 1) % len(pattern)]
            # Deterministic pseudo-realistic pre-booked seats (~35% occupied)
            digest = hashlib.md5(
                f"{train_no}:{journey_date}:{class_code}:{coach}:{b_no}".encode()
            ).digest()
            is_prebooked = (digest[0] % 100) < 35
            status = "BOOKED" if is_prebooked else "AVAILABLE"
            pnr = "PREBOOKED" if is_prebooked else None
            rows_to_insert.append(
                (train_no, journey_date, class_code, coach, b_no, b_type, status, pnr)
            )

    conn.executemany(
        """
        INSERT OR IGNORE INTO seat_inventory
        (train_no, journey_date, class_code, coach, berth_no, berth_type, status, pnr)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )
