"""Multi-Core Parallel Booking Simulator with Cache Coherence & Shared L2 Contention.

Models N concurrent CPU cores processing Indian Rail booking requests:
- Private L1 caches per core + Shared L2 cache + Main Memory
- Snooping / MESI-style invalidation tracking on shared hot-train/seat-map writes
- Shared L2 / memory bus contention delay scaling with active core concurrency
- Per-core and aggregate CPI, hit ratios, coherence misses, speedup, and throughput
"""

from __future__ import annotations

from dataclasses import dataclass

from simulator.cache import CacheLevel, CacheLevelConfig
from simulator.exceptions import InvalidConfigurationError
from simulator.workload import MemoryRequest


@dataclass
class ParallelConfig:
    num_cores: int = 4
    l1_config: CacheLevelConfig | None = None
    l2_config: CacheLevelConfig | None = None
    main_memory_latency_cycles: int = 100
    base_cpu_cycles_per_op: int = 2
    coherence_invalidation_penalty_cycles: int = 12
    l2_port_contention_factor: float = 0.18
    address_bits: int = 24
    cpu_clock_ghz: float = 2.5
    seed: int = 42

    def validate(self) -> None:
        if not (1 <= self.num_cores <= 16):
            raise InvalidConfigurationError(
                "num_cores must be between 1 and 16.",
                {"num_cores": self.num_cores},
            )
        if self.main_memory_latency_cycles < 1 or self.base_cpu_cycles_per_op < 1:
            raise InvalidConfigurationError("Cycle latencies must be >= 1.")


def run_parallel_simulation(requests: list[MemoryRequest], config: ParallelConfig) -> dict:
    """Execute concurrent multi-core booking requests across private L1s + shared L2."""
    config.validate()

    l1_cfg = config.l1_config or CacheLevelConfig(
        name="L1",
        size_bytes=2048,
        block_size_bytes=64,
        associativity=4,
        replacement_policy="LRU",
        write_policy="write-back",
        hit_latency_cycles=1,
    )
    l2_cfg = config.l2_config or CacheLevelConfig(
        name="L2",
        size_bytes=16384,
        block_size_bytes=64,
        associativity=8,
        replacement_policy="LRU",
        write_policy="write-back",
        hit_latency_cycles=10,
    )
    l1_cfg.validate()
    l2_cfg.validate()

    private_l1s = [
        CacheLevel(
            CacheLevelConfig(
                name=f"L1-Core{c}",
                size_bytes=l1_cfg.size_bytes,
                block_size_bytes=l1_cfg.block_size_bytes,
                associativity=l1_cfg.associativity,
                replacement_policy=l1_cfg.replacement_policy,
                write_policy=l1_cfg.write_policy,
                hit_latency_cycles=l1_cfg.hit_latency_cycles,
            ),
            address_bits=config.address_bits,
            seed=config.seed + c,
        )
        for c in range(config.num_cores)
    ]
    shared_l2 = CacheLevel(l2_cfg, address_bits=config.address_bits, seed=config.seed + 100)

    # Track which cores currently hold each L1 block address for MESI invalidation modeling
    block_sharers: dict[int, set[int]] = {}
    core_cycles = [0 for _ in range(config.num_cores)]
    core_ops = [0 for _ in range(config.num_cores)]
    core_coherence_misses = [0 for _ in range(config.num_cores)]
    invalidated_blocks_for_core: list[set[int]] = [set() for _ in range(config.num_cores)]

    total_invalidations = 0
    total_coherence_misses = 0
    total_l2_contention_cycles = 0

    for idx, req in enumerate(requests):
        cid = req.core_id % config.num_cores
        addr = req.virtual_address  # physical or mapped address
        l1 = private_l1s[cid]
        block_addr = addr >> l1_cfg.offset_bits

        core_ops[cid] += 1
        op_cycles = config.base_cpu_cycles_per_op + l1_cfg.hit_latency_cycles

        # Check if this core's line was invalidated by another core's write
        was_invalidated = block_addr in invalidated_blocks_for_core[cid]
        if was_invalidated:
            for cache_set in l1.sets:
                for line in cache_set:
                    if line.valid and line.block_addr == block_addr:
                        line.valid = False
            invalidated_blocks_for_core[cid].discard(block_addr)

        l1_res = l1.probe(addr, req.op)
        if not l1_res["hit"]:
            if was_invalidated:
                total_coherence_misses += 1
                core_coherence_misses[cid] += 1
                op_cycles += config.coherence_invalidation_penalty_cycles

            # Shared L2 access with multi-core contention overhead
            l2_res = shared_l2.probe(addr, "R")
            contention_penalty = int(
                round(l2_cfg.hit_latency_cycles * config.l2_port_contention_factor * max(0, config.num_cores - 1))
            )
            total_l2_contention_cycles += contention_penalty
            op_cycles += l2_cfg.hit_latency_cycles + contention_penalty

            if not l2_res["hit"]:
                op_cycles += config.main_memory_latency_cycles
                shared_l2.install_block(addr, dirty=False)

            l1_fill = l1.install_block(addr, dirty=(req.op == "W" and l1_cfg.write_policy == "write-back"))
            if l1_fill["evicted"] and l1_fill["evicted_address"] is not None:
                ev_b = l1_fill["evicted_address"] >> l1_cfg.offset_bits
                if ev_b in block_sharers:
                    block_sharers[ev_b].discard(cid)

        # On Write, invalidate all other cores sharing this block (MESI Write-Invalidate)
        if req.op == "W":
            sharers = block_sharers.get(block_addr, set())
            other_sharers = [other for other in sharers if other != cid]
            for other in other_sharers:
                invalidated_blocks_for_core[other].add(block_addr)
                total_invalidations += 1
            block_sharers[block_addr] = {cid}
        else:
            block_sharers.setdefault(block_addr, set()).add(cid)

        core_cycles[cid] += op_cycles

    # Wall-clock parallel cycles = max across cores (critical path)
    parallel_wall_cycles = max(core_cycles) if core_cycles else 0
    total_sequential_cycles = sum(core_cycles)
    total_ops = sum(core_ops)

    agg_l1_hits = sum(c.stats.hits for c in private_l1s)
    agg_l1_misses = sum(c.stats.misses for c in private_l1s)
    agg_l1_accesses = sum(c.stats.accesses for c in private_l1s)
    agg_l1_hit_ratio = (agg_l1_hits / agg_l1_accesses) if agg_l1_accesses else 0.0

    l2_metrics = shared_l2.get_metrics()
    avg_cpi = (total_sequential_cycles / total_ops) if total_ops else 0.0
    effective_speedup = (total_sequential_cycles / parallel_wall_cycles) if parallel_wall_cycles else 1.0
    wall_seconds = parallel_wall_cycles / (config.cpu_clock_ghz * 1e9) if parallel_wall_cycles else 0.0
    throughput_kops = (total_ops / wall_seconds / 1000.0) if wall_seconds > 0 else 0.0

    per_core = []
    for cid in range(config.num_cores):
        m = private_l1s[cid].get_metrics()
        per_core.append(
            {
                "core_id": cid,
                "ops": core_ops[cid],
                "cycles": core_cycles[cid],
                "cpi": round(core_cycles[cid] / max(1, core_ops[cid]), 3),
                "l1_hit_ratio": m["hit_ratio"],
                "l1_misses": m["misses"],
                "coherence_misses": core_coherence_misses[cid],
            }
        )

    return {
        "num_cores": config.num_cores,
        "total_ops": total_ops,
        "parallel_wall_cycles": parallel_wall_cycles,
        "total_core_cycles": total_sequential_cycles,
        "effective_speedup": round(effective_speedup, 3),
        "avg_cpi": round(avg_cpi, 4),
        "aggregate_l1_hit_ratio": round(agg_l1_hit_ratio, 6),
        "shared_l2_hit_ratio": l2_metrics["hit_ratio"],
        "coherence_invalidations": total_invalidations,
        "coherence_misses": total_coherence_misses,
        "l2_contention_cycles": total_l2_contention_cycles,
        "throughput_k_requests_per_sec": round(throughput_kops, 2),
        "per_core": per_core,
        "shared_l2": l2_metrics,
    }
