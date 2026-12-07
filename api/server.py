"""FastAPI REST server for the Indian Rail Ticketing COA Memory Subsystem Simulator."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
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

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
HARDWARE_DIR = ROOT_DIR / "hardware"

app = FastAPI(
    title="Indian Rail Ticketing COA Simulator",
    description="Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers (UE25CS2302)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(SimulatorError)
async def simulator_error_handler(_request: Request, exc: SimulatorError) -> JSONResponse:
    return JSONResponse(status_code=400, content=exc.to_dict())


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


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "Frontend not found. Use /api/docs for API."}
