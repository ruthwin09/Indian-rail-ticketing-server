"""FastAPI REST server for the Indian Rail Ticketing COA Memory Subsystem Simulator."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from simulator.cache import ReplacementPolicy, WritePolicy
from simulator.engine import (
    FullSimulationRequest,
    run_design_sweep,
    run_integrated_simulation,
    simulate_tag_comparator_circuit,
)
from simulator.exceptions import SimulatorError
from simulator.ieee754 import (
    RAIL_CLASSES,
    RoundingMode,
    calculate_rail_fare_ieee754,
    evaluate_fp32_alu_op,
)
from simulator.io_dma import IOConfig, simulate_io_comparison
from simulator.workload import WorkloadMode
from ticketing.database import init_db
from ticketing.service import (
    TicketingError,
    cancel_booking,
    confirm_booking_and_pay,
    get_booking_by_pnr,
    get_coach_seat_map,
    hold_seats,
    list_bookings,
    list_stations,
    quote_fare,
    release_hold,
    search_trains,
)
from ticketing.telemetry import live_coa_monitor

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
HARDWARE_DIR = ROOT_DIR / "hardware"

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="RailMitra — Indian Rail Ticketing Platform & COA Memory Simulator",
    description="RailMitra production-grade Indian Rail Ticketing & Payment Portal powered by a live COA Cache, VM/TLB, IEEE 754 FP32 & DMA Simulation Engine (UE25CS2302)",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(TicketingError)
async def ticketing_error_handler(_request: Request, exc: TicketingError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.to_dict())


@app.exception_handler(SimulatorError)
async def simulator_error_handler(_request: Request, exc: SimulatorError) -> JSONResponse:
    status = exc.status_code if isinstance(exc, TicketingError) else 400
    return JSONResponse(status_code=status, content=exc.to_dict())


class SimulationPayload(BaseModel):
    workload_mode: WorkloadMode = "peak_tatkal"
    num_requests: int = 2000
    request_rate_rps: int = 12000
    locality: float = 0.80
    write_ratio: float | None = None
    num_cores: int = 4
    seed: int = 42

    l1_size_bytes: int = 2048
    l1_block_size_bytes: int = 64
    l1_associativity: int = 4
    l1_replacement: ReplacementPolicy = "LRU"
    l1_write_policy: WritePolicy = "write-back"
    l1_hit_cycles: int = 1

    l2_enabled: bool = True
    l2_size_bytes: int = 16384
    l2_block_size_bytes: int = 64
    l2_associativity: int = 8
    l2_replacement: ReplacementPolicy = "LRU"
    l2_write_policy: WritePolicy = "write-back"
    l2_hit_cycles: int = 10
    main_memory_latency_cycles: int = 100

    physical_memory_bytes: int = 262144
    page_size_bytes: int = 4096
    tlb_entries: int = 16
    tlb_associativity: int = 16
    tlb_policy: str = "LRU"
    page_replacement_policy: str = "LRU"

    base_fare: float = 1450.75
    train_class: str = "3A"
    passengers: int = 2
    is_tatkal: bool = True
    rounding_mode: RoundingMode = "round_nearest_even"

    io_transfer_bytes: int = 4096
    cpu_clock_ghz: float = 2.5

    def to_engine_request(self) -> FullSimulationRequest:
        return FullSimulationRequest(**self.model_dump())


class SweepPayload(BaseModel):
    config: SimulationPayload = Field(default_factory=SimulationPayload)
    sweep_axis: str = "associativity"


class RailFarePayload(BaseModel):
    base_fare: float = 1450.75
    train_class: str = "3A"
    passengers: int = 2
    is_tatkal: bool = True
    convenience_fee: float = 35.40
    cancellation_hours_before: float | None = 24.0
    rounding_mode: RoundingMode = "round_nearest_even"
    trap_exceptions: bool = False


class FP32AluPayload(BaseModel):
    operand_a: float = 1450.75
    operand_b: float = 0.05
    operation: Literal["add", "sub", "mul", "div"] = "mul"
    rounding_mode: RoundingMode = "round_nearest_even"
    trap_exceptions: bool = True


class IOPayload(BaseModel):
    transfer_size_bytes: int = 4096
    word_size_bytes: int = 4
    interrupt_block_bytes: int = 128
    cpu_clock_ghz: float = 2.5
    device_latency_cycles: int = 240
    poll_loop_cycles: int = 8
    cpu_copy_cycles_per_word: int = 2
    isr_overhead_cycles: int = 45
    dma_setup_cycles: int = 24
    dma_bus_cycles_per_word: int = 1
    dma_completion_irq_cycles: int = 30


class TagComparatorPayload(BaseModel):
    address: int = 0x041248
    cache_size_bytes: int = 2048
    block_size_bytes: int = 64
    associativity: int = 4
    way_tags: list[dict] | None = None


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "indian-rail-coa-simulator", "rail_classes": RAIL_CLASSES}


@app.post("/api/simulate")
def api_simulate(payload: SimulationPayload) -> dict:
    return run_integrated_simulation(payload.to_engine_request())


@app.post("/api/sweep")
def api_sweep(payload: SweepPayload) -> dict:
    return run_design_sweep(payload.config.to_engine_request(), sweep_axis=payload.sweep_axis)


@app.post("/api/ieee754/fare")
def api_ieee754_fare(payload: RailFarePayload) -> dict:
    return calculate_rail_fare_ieee754(
        base_fare=payload.base_fare,
        train_class=payload.train_class,
        passengers=payload.passengers,
        is_tatkal=payload.is_tatkal,
        convenience_fee=payload.convenience_fee,
        cancellation_hours_before=payload.cancellation_hours_before,
        rounding_mode=payload.rounding_mode,
        trap_exceptions=payload.trap_exceptions,
    )


@app.post("/api/ieee754/alu")
def api_ieee754_alu(payload: FP32AluPayload) -> dict:
    return evaluate_fp32_alu_op(
        operand_a=payload.operand_a,
        operand_b=payload.operand_b,
        operation=payload.operation,
        rounding_mode=payload.rounding_mode,
        trap_exceptions=payload.trap_exceptions,
    )


@app.post("/api/io/compare")
def api_io_compare(payload: IOPayload) -> dict:
    return simulate_io_comparison(IOConfig(**payload.model_dump()))


@app.post("/api/hardware/tag-comparator")
def api_tag_comparator(payload: TagComparatorPayload) -> dict:
    return simulate_tag_comparator_circuit(
        address=payload.address,
        cache_size_bytes=payload.cache_size_bytes,
        block_size_bytes=payload.block_size_bytes,
        associativity=payload.associativity,
        way_tags=payload.way_tags,
    )


@app.get("/api/hardware/artifacts")
def api_hardware_artifacts() -> dict:
    artifacts = []
    if HARDWARE_DIR.exists():
        for file_path in sorted(HARDWARE_DIR.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(HARDWARE_DIR).as_posix()
                try:
                    content = file_path.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    content = ""
                artifacts.append(
                    {
                        "path": rel,
                        "name": file_path.name,
                        "category": file_path.parent.name,
                        "size_bytes": file_path.stat().st_size,
                        "content": content[:12000],
                    }
                )
    return {"artifacts": artifacts}


class SeatRef(BaseModel):
    coach: str
    berth_no: int


class QuotePayload(BaseModel):
    train_no: str
    class_code: str
    quota: str = "GENERAL"
    passengers_count: int = 1
    insurance_opted: bool = True


class HoldPayload(BaseModel):
    train_no: str
    journey_date: str
    class_code: str
    seats: list[SeatRef]
    hold_ttl_seconds: int = 300


class ReleaseHoldPayload(BaseModel):
    hold_token: str


class PassengerPayload(BaseModel):
    name: str
    age: int
    gender: str = "M"
    berth_pref: str = "No Pref"
    meal_pref: str = "None"


class BookAndPayPayload(BaseModel):
    hold_token: str
    train_no: str
    journey_date: str
    class_code: str
    quota: str = "GENERAL"
    passengers: list[PassengerPayload]
    contact_email: str
    contact_phone: str
    payment_method: str
    payment_details: dict = Field(default_factory=dict)
    insurance_opted: bool = True
    simulate_gateway_failure: bool = False


class CancelBookingPayload(BaseModel):
    pnr: str
    passenger_ids: list[int] | None = None
    hours_before_departure: float = 24.0


@app.get("/api/rail/stations")
def api_rail_stations() -> dict:
    return {"stations": list_stations()}


@app.get("/api/rail/trains")
def api_rail_trains(
    source_code: str = "ALL",
    dest_code: str = "ALL",
    journey_date: str | None = None,
    quota: str = "GENERAL",
    class_code: str | None = None,
) -> dict:
    return search_trains(
        source_code=source_code,
        dest_code=dest_code,
        journey_date=journey_date,
        quota=quota,
        class_code=class_code,
    )


@app.get("/api/rail/seat-map")
def api_rail_seat_map(train_no: str, journey_date: str, class_code: str) -> dict:
    return get_coach_seat_map(
        train_no=train_no,
        journey_date=journey_date,
        class_code=class_code,
    )


@app.post("/api/rail/quote")
def api_rail_quote(payload: QuotePayload) -> dict:
    return quote_fare(**payload.model_dump())


@app.post("/api/rail/hold")
def api_rail_hold(payload: HoldPayload) -> dict:
    return hold_seats(
        train_no=payload.train_no,
        journey_date=payload.journey_date,
        class_code=payload.class_code,
        seats=[s.model_dump() for s in payload.seats],
        hold_ttl_seconds=payload.hold_ttl_seconds,
    )


@app.post("/api/rail/release-hold")
def api_rail_release_hold(payload: ReleaseHoldPayload) -> dict:
    return release_hold(payload.hold_token)


@app.post("/api/rail/book-and-pay")
def api_rail_book_and_pay(payload: BookAndPayPayload) -> dict:
    return confirm_booking_and_pay(
        hold_token=payload.hold_token,
        train_no=payload.train_no,
        journey_date=payload.journey_date,
        class_code=payload.class_code,
        quota=payload.quota,
        passengers=[p.model_dump() for p in payload.passengers],
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        payment_method=payload.payment_method,
        payment_details=payload.payment_details,
        insurance_opted=payload.insurance_opted,
        simulate_gateway_failure=payload.simulate_gateway_failure,
    )


@app.get("/api/rail/bookings")
def api_rail_bookings(limit: int = 30) -> dict:
    return {"bookings": list_bookings(limit=limit)}


@app.get("/api/rail/pnr/{pnr}")
def api_rail_pnr(pnr: str) -> dict:
    return get_booking_by_pnr(pnr)


@app.post("/api/rail/cancel")
def api_rail_cancel(payload: CancelBookingPayload) -> dict:
    return cancel_booking(
        pnr=payload.pnr,
        passenger_ids=payload.passenger_ids,
        hours_before_departure=payload.hours_before_departure,
    )


@app.get("/api/live-telemetry")
def api_live_telemetry() -> dict:
    return live_coa_monitor.snapshot()


@app.post("/api/live-telemetry/reset")
def api_live_telemetry_reset() -> dict:
    live_coa_monitor.reset()
    return live_coa_monitor.snapshot()


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/favicon.ico")
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/")
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Frontend not found. Use /api/docs for API."}
