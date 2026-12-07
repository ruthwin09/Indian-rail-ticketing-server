"""Integrated End-to-End COA Memory-Subsystem Simulation Engine.

Connects:
  Workload Trace -> Virtual Memory (TLB + Page Table) -> Multi-Level Cache (L1 + L2 + RAM)
  + IEEE 754 Fee ALU + DMA Storage Persistence + Multi-Core Parallel Scaling
Also provides parameter sweep benchmarks for design evaluation graphs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from simulator.cache import (
    CacheHierarchy,
    CacheHierarchyConfig,
    CacheLevel,
    CacheLevelConfig,
    ReplacementPolicy,
    WritePolicy,
)
from simulator.exceptions import InvalidConfigurationError
from simulator.ieee754 import RoundingMode, calculate_rail_fare_ieee754
from simulator.io_dma import IOConfig, simulate_io_comparison
from simulator.parallel import ParallelConfig, run_parallel_simulation
from simulator.virtual_memory import VirtualMemoryConfig, VirtualMemoryManager
from simulator.workload import WorkloadConfig, WorkloadMode, generate_workload


@dataclass
class FullSimulationRequest:
    # Workload
    workload_mode: WorkloadMode = "peak_tatkal"
    num_requests: int = 2000
    request_rate_rps: int = 12000
    locality: float = 0.80
    write_ratio: float | None = None
    num_cores: int = 4
    seed: int = 42

    # L1 Cache
    l1_size_bytes: int = 2048
    l1_block_size_bytes: int = 64
    l1_associativity: int = 4
    l1_replacement: ReplacementPolicy = "LRU"
    l1_write_policy: WritePolicy = "write-back"
    l1_hit_cycles: int = 1

    # L2 Cache
    l2_enabled: bool = True
    l2_size_bytes: int = 16384
    l2_block_size_bytes: int = 64
    l2_associativity: int = 8
    l2_replacement: ReplacementPolicy = "LRU"
    l2_write_policy: WritePolicy = "write-back"
    l2_hit_cycles: int = 10
    main_memory_latency_cycles: int = 100

    # Virtual Memory
    physical_memory_bytes: int = 262144
    page_size_bytes: int = 4096
    tlb_entries: int = 16
    tlb_associativity: int = 16
    tlb_policy: str = "LRU"
    page_replacement_policy: str = "LRU"

    # IEEE 754 Fee Processing
    base_fare: float = 1450.75
    train_class: str = "3A"
    passengers: int = 2
    is_tatkal: bool = True
    rounding_mode: RoundingMode = "round_nearest_even"

    # DMA & I/O
    io_transfer_bytes: int = 4096
    cpu_clock_ghz: float = 2.5


def run_integrated_simulation(req: FullSimulationRequest) -> dict:
    """Run the full end-to-end memory subsystem simulation."""
    wl_cfg = WorkloadConfig(
        mode=req.workload_mode,
        num_requests=req.num_requests,
        request_rate_rps=req.request_rate_rps,
        locality=req.locality,
        write_ratio=req.write_ratio,
        num_cores=req.num_cores,
        seed=req.seed,
    )
    workload = generate_workload(wl_cfg)
    requests = workload["requests"]

    vm_cfg = VirtualMemoryConfig(
        virtual_address_bits=wl_cfg.address_space_bits,
        physical_memory_bytes=req.physical_memory_bytes,
        page_size_bytes=req.page_size_bytes,
        tlb_entries=req.tlb_entries,
        tlb_associativity=req.tlb_associativity,
        tlb_policy=req.tlb_policy,  # type: ignore[arg-type]
        page_replacement_policy=req.page_replacement_policy,  # type: ignore[arg-type]
    )
    vm = VirtualMemoryManager(vm_cfg)

    l1_cfg = CacheLevelConfig(
        name="L1",
        size_bytes=req.l1_size_bytes,
        block_size_bytes=req.l1_block_size_bytes,
        associativity=req.l1_associativity,
        replacement_policy=req.l1_replacement,
        write_policy=req.l1_write_policy,
        hit_latency_cycles=req.l1_hit_cycles,
    )
    l2_cfg = (
        CacheLevelConfig(
            name="L2",
            size_bytes=req.l2_size_bytes,
            block_size_bytes=req.l2_block_size_bytes,
            associativity=req.l2_associativity,
            replacement_policy=req.l2_replacement,
            write_policy=req.l2_write_policy,
            hit_latency_cycles=req.l2_hit_cycles,
        )
        if req.l2_enabled
        else None
    )

    hierarchy_cfg = CacheHierarchyConfig(
        l1=l1_cfg,
        l2=l2_cfg,
        main_memory_latency_cycles=req.main_memory_latency_cycles,
        address_bits=wl_cfg.address_space_bits,
        seed=req.seed,
    )
    cache = CacheHierarchy(hierarchy_cfg)

    trace_sample = []
    base_instruction_cycles = 0
    for idx, mem_req in enumerate(requests):
        vm_res = vm.translate(mem_req.virtual_address, op=mem_req.op)
        cache_res = cache.access(vm_res["physical_address"], op=mem_req.op)
        base_instruction_cycles += 2  # base decode/execute cycles per memory op

        if idx < 40:
            trace_sample.append(
                {
                    "seq_id": mem_req.seq_id,
                    "core_id": mem_req.core_id,
                    "op": mem_req.op,
                    "category": mem_req.category,
                    "train_no": mem_req.train_no,
                    "description": mem_req.description,
                    "va_hex": vm_res["virtual_address_hex"],
                    "pa_hex": vm_res["physical_address_hex"],
                    "vpn": vm_res["vpn"],
                    "pfn": vm_res["pfn"],
                    "tlb_hit": vm_res["tlb_hit"],
                    "page_fault": vm_res["page_fault"],
                    "l1_hit": cache_res["l1_hit"],
                    "l2_hit": cache_res["l2_hit"],
                    "resolved_at": cache_res["resolved_at"],
                    "total_step_cycles": 2 + vm_res["vm_cycles"] + cache_res["cycles"],
                }
            )

    vm_metrics = vm.get_metrics()
    cache_metrics = cache.get_metrics()

    # IEEE 754 Fee Processing for booking transactions
    tx_count = max(1, workload["summary"]["category_counts"]["booking_tx"])
    fee_result = calculate_rail_fare_ieee754(
        base_fare=req.base_fare,
        train_class=req.train_class,
        passengers=req.passengers,
        is_tatkal=req.is_tatkal,
        rounding_mode=req.rounding_mode,
    )
    fp_alu_total_cycles = tx_count * fee_result["primary"]["alu_cycles"]

    # I/O & DMA storage persistence (scaled by page swaps + booking log flushes)
    io_result = simulate_io_comparison(
        IOConfig(transfer_size_bytes=req.io_transfer_bytes, cpu_clock_ghz=req.cpu_clock_ghz)
    )
    dma_cycles_saved = io_result["summary"]["max_cpu_cycles_saved_by_dma"]

    # Parallel multi-core evaluation
    parallel_res = run_parallel_simulation(
        requests,
        ParallelConfig(
            num_cores=req.num_cores,
            l1_config=l1_cfg,
            l2_config=l2_cfg,
            main_memory_latency_cycles=req.main_memory_latency_cycles,
            address_bits=wl_cfg.address_space_bits,
            cpu_clock_ghz=req.cpu_clock_ghz,
            seed=req.seed,
        ),
    )

    total_execution_cycles = (
        base_instruction_cycles
        + vm_metrics["total_vm_cycles"]
        + cache_metrics["total_memory_cycles"]
        + fp_alu_total_cycles
        + io_result["modes"][2]["cpu_busy_cycles"]  # using DMA Burst CPU overhead
    )
    cpi = total_execution_cycles / max(1, req.num_requests)

    return {
        "kpis": {
            "l1_hit_ratio": cache_metrics["l1"]["hit_ratio"],
            "l2_hit_ratio": cache_metrics["l2"]["hit_ratio"] if cache_metrics["l2"] else None,
            "global_hit_ratio": cache_metrics["global_hit_ratio"],
            "theoretical_amat_cycles": cache_metrics["theoretical_amat_cycles"],
            "effective_amat_cycles": cache_metrics["effective_amat_cycles"],
            "tlb_hit_rate": vm_metrics["tlb_hit_rate"],
            "page_fault_rate": vm_metrics["page_fault_rate"],
            "page_faults": vm_metrics["page_faults"],
            "total_execution_cycles": total_execution_cycles,
            "cpi": round(cpi, 4),
            "cpu_cycles_saved_by_dma": dma_cycles_saved,
            "parallel_speedup": parallel_res["effective_speedup"],
            "coherence_misses": parallel_res["coherence_misses"],
            "throughput_krps": parallel_res["throughput_k_requests_per_sec"],
        },
        "workload": workload["summary"],
        "cache": cache_metrics,
        "cache_snapshot": {
            "l1_sets": cache.l1.snapshot_sets(max_sets=16),
            "l2_sets": cache.l2.snapshot_sets(max_sets=16) if cache.l2 else [],
        },
        "virtual_memory": vm_metrics,
        "vm_snapshot": vm.snapshot_state(max_pages=24),
        "ieee754_fee": fee_result,
        "io_dma": io_result,
        "parallel": parallel_res,
        "trace_sample": trace_sample,
    }


def run_design_sweep(
    base_req: FullSimulationRequest,
    sweep_axis: str = "associativity",
) -> dict:
    """Sweep a single architectural dimension and collect comparative metrics for charts."""
    valid_axes = ("associativity", "l1_size", "replacement_policy", "num_cores", "block_size")
    if sweep_axis not in valid_axes:
        raise InvalidConfigurationError(
            f"Unsupported sweep_axis '{sweep_axis}'. Choose from {valid_axes}."
        )

    results = []
    wl = generate_workload(
        WorkloadConfig(
            mode=base_req.workload_mode,
            num_requests=min(base_req.num_requests, 3000),
            request_rate_rps=base_req.request_rate_rps,
            locality=base_req.locality,
            write_ratio=base_req.write_ratio,
            num_cores=base_req.num_cores,
            seed=base_req.seed,
        )
    )
    requests = wl["requests"]

    if sweep_axis == "associativity":
        total_blocks = base_req.l1_size_bytes // base_req.l1_block_size_bytes
        points = [a for a in (1, 2, 4, 8, total_blocks) if a <= total_blocks and total_blocks % a == 0]
        # deduplicate preserving order
        seen = []
        for p in points:
            if p not in seen:
                seen.append(p)
        for assoc in seen:
            l1 = CacheLevelConfig(
                name="L1",
                size_bytes=base_req.l1_size_bytes,
                block_size_bytes=base_req.l1_block_size_bytes,
                associativity=assoc,
                replacement_policy=base_req.l1_replacement,
                write_policy=base_req.l1_write_policy,
                hit_latency_cycles=base_req.l1_hit_cycles,
            )
            l2 = (
                CacheLevelConfig(
                    name="L2",
                    size_bytes=base_req.l2_size_bytes,
                    block_size_bytes=base_req.l2_block_size_bytes,
                    associativity=base_req.l2_associativity,
                    replacement_policy=base_req.l2_replacement,
                    write_policy=base_req.l2_write_policy,
                    hit_latency_cycles=base_req.l2_hit_cycles,
                )
                if base_req.l2_enabled
                else None
            )
            ch = CacheHierarchy(CacheHierarchyConfig(l1=l1, l2=l2, main_memory_latency_cycles=base_req.main_memory_latency_cycles))
            for r in requests:
                ch.access(r.virtual_address, r.op)
            m = ch.get_metrics()
            results.append(
                {
                    "label": l1.mapping_type,
                    "value": assoc,
                    "l1_hit_ratio": m["l1"]["hit_ratio"],
                    "amat": m["theoretical_amat_cycles"],
                    "conflict_misses": m["l1"]["conflict_misses"],
                    "capacity_misses": m["l1"]["capacity_misses"],
                }
            )

    elif sweep_axis == "l1_size":
        for size in (512, 1024, 2048, 4096, 8192, 16384):
            if size < base_req.l1_block_size_bytes:
                continue
            assoc = min(base_req.l1_associativity, size // base_req.l1_block_size_bytes)
            l1 = CacheLevelConfig(
                name="L1",
                size_bytes=size,
                block_size_bytes=base_req.l1_block_size_bytes,
                associativity=assoc,
                replacement_policy=base_req.l1_replacement,
                write_policy=base_req.l1_write_policy,
            )
            l2 = CacheLevelConfig(
                name="L2",
                size_bytes=max(size, base_req.l2_size_bytes),
                block_size_bytes=base_req.l2_block_size_bytes,
                associativity=base_req.l2_associativity,
            ) if base_req.l2_enabled else None
            ch = CacheHierarchy(CacheHierarchyConfig(l1=l1, l2=l2, main_memory_latency_cycles=base_req.main_memory_latency_cycles))
            for r in requests:
                ch.access(r.virtual_address, r.op)
            m = ch.get_metrics()
            results.append(
                {
                    "label": f"{size // 1024} KB" if size >= 1024 else f"{size} B",
                    "value": size,
                    "l1_hit_ratio": m["l1"]["hit_ratio"],
                    "amat": m["theoretical_amat_cycles"],
                    "conflict_misses": m["l1"]["conflict_misses"],
                    "capacity_misses": m["l1"]["capacity_misses"],
                }
            )

    elif sweep_axis == "block_size":
        for bsize in (16, 32, 64, 128, 256):
            if bsize > base_req.l1_size_bytes:
                continue
            assoc = min(base_req.l1_associativity, base_req.l1_size_bytes // bsize)
            l1 = CacheLevelConfig(
                name="L1",
                size_bytes=base_req.l1_size_bytes,
                block_size_bytes=bsize,
                associativity=assoc,
                replacement_policy=base_req.l1_replacement,
                write_policy=base_req.l1_write_policy,
            )
            ch = CacheHierarchy(CacheHierarchyConfig(l1=l1, l2=None, main_memory_latency_cycles=base_req.main_memory_latency_cycles))
            for r in requests:
                ch.access(r.virtual_address, r.op)
            m = ch.get_metrics()
            results.append(
                {
                    "label": f"{bsize} B",
                    "value": bsize,
                    "l1_hit_ratio": m["l1"]["hit_ratio"],
                    "amat": m["theoretical_amat_cycles"],
                    "compulsory_misses": m["l1"]["compulsory_misses"],
                    "conflict_misses": m["l1"]["conflict_misses"],
                }
            )

    elif sweep_axis == "replacement_policy":
        for policy in ("LRU", "FIFO", "Random"):
            l1 = CacheLevelConfig(
                name="L1",
                size_bytes=base_req.l1_size_bytes,
                block_size_bytes=base_req.l1_block_size_bytes,
                associativity=base_req.l1_associativity,
                replacement_policy=policy,  # type: ignore[arg-type]
                write_policy=base_req.l1_write_policy,
            )
            ch = CacheHierarchy(CacheHierarchyConfig(l1=l1, l2=None, main_memory_latency_cycles=base_req.main_memory_latency_cycles))
            for r in requests:
                ch.access(r.virtual_address, r.op)
            m = ch.get_metrics()
            results.append(
                {
                    "label": policy,
                    "value": policy,
                    "l1_hit_ratio": m["l1"]["hit_ratio"],
                    "amat": m["theoretical_amat_cycles"],
                    "evictions": m["l1"]["evictions"],
                }
            )

    elif sweep_axis == "num_cores":
        for cores in (1, 2, 4, 8, 12):
            wl_c = generate_workload(
                WorkloadConfig(
                    mode=base_req.workload_mode,
                    num_requests=min(base_req.num_requests, 2500),
                    locality=base_req.locality,
                    num_cores=cores,
                    seed=base_req.seed,
                )
            )
            p_res = run_parallel_simulation(
                wl_c["requests"],
                ParallelConfig(num_cores=cores, cpu_clock_ghz=base_req.cpu_clock_ghz),
            )
            results.append(
                {
                    "label": f"{cores} Core{'s' if cores > 1 else ''}",
                    "value": cores,
                    "l1_hit_ratio": p_res["aggregate_l1_hit_ratio"],
                    "speedup": p_res["effective_speedup"],
                    "coherence_misses": p_res["coherence_misses"],
                    "throughput_krps": p_res["throughput_k_requests_per_sec"],
                }
            )

    return {"sweep_axis": sweep_axis, "points": results}


def simulate_tag_comparator_circuit(
    address: int,
    cache_size_bytes: int = 2048,
    block_size_bytes: int = 64,
    associativity: int = 4,
    way_tags: list[dict] | None = None,
) -> dict:
    """Gate-level simulation of a CircuitVerse Set-Associative Tag Comparator block."""
    cfg = CacheLevelConfig(
        name="HW-TagCmp",
        size_bytes=cache_size_bytes,
        block_size_bytes=block_size_bytes,
        associativity=associativity,
    )
    cfg.validate()
    lvl = CacheLevel(cfg, address_bits=24)
    decoded = lvl.decode_address(address)

    if way_tags is None:
        # Provide illustrative default ways matching way 1 if user didn't supply custom ways
        way_tags = [
            {"way": w, "valid": w in (0, 1), "tag": (decoded["tag"] if w == 1 else (decoded["tag"] ^ (w + 3)))}
            for w in range(associativity)
        ]

    way_gates = []
    any_hit = False
    hit_way = None
    for w_info in way_tags[:associativity]:
        valid = bool(w_info.get("valid", False))
        stored_tag = int(w_info.get("tag", 0))
        xnor_match = stored_tag == decoded["tag"]
        and_hit = valid and xnor_match
        if and_hit and not any_hit:
            any_hit = True
            hit_way = w_info.get("way", len(way_gates))
        way_gates.append(
            {
                "way": w_info.get("way", len(way_gates)),
                "valid_bit": int(valid),
                "stored_tag_hex": f"0x{stored_tag:X}",
                "incoming_tag_hex": decoded["tag_hex"],
                "xnor_comparator_out": int(xnor_match),
                "and_hit_out": int(and_hit),
            }
        )

    return {
        "decoded_address": decoded,
        "way_comparators": way_gates,
        "or_gate_cache_hit": int(any_hit),
        "hit_way": hit_way,
    }
