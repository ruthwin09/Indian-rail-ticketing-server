"""Live COA Hardware Telemetry Monitor driven by real ticketing portal requests."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import threading
from typing import Literal

from simulator.cache import CacheHierarchy, CacheHierarchyConfig, CacheLevelConfig
from simulator.io_dma import IOConfig, simulate_io_comparison
from simulator.virtual_memory import VirtualMemoryConfig, VirtualMemoryManager
from simulator.workload import SEGMENT_BASES


class LiveCOAServerMonitor:
    """Thread-safe persistent COA subsystem tracker hooked to live booking traffic."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.vm = VirtualMemoryManager(
                VirtualMemoryConfig(
                    virtual_address_bits=21,
                    physical_memory_bytes=262144,
                    page_size_bytes=4096,
                    tlb_entries=16,
                    tlb_associativity=16,
                )
            )
            self.cache = CacheHierarchy(
                CacheHierarchyConfig(
                    l1=CacheLevelConfig(
                        name="L1",
                        size_bytes=2048,
                        block_size_bytes=64,
                        associativity=4,
                        replacement_policy="LRU",
                        write_policy="write-back",
                        hit_latency_cycles=1,
                    ),
                    l2=CacheLevelConfig(
                        name="L2",
                        size_bytes=16384,
                        block_size_bytes=64,
                        associativity=8,
                        replacement_policy="LRU",
                        write_policy="write-back",
                        hit_latency_cycles=10,
                    ),
                    main_memory_latency_cycles=100,
                    address_bits=21,
                )
            )
            self.dma_cycles_saved_total = 0
            self.fp32_alu_cycles_total = 0
            self.total_portal_events = 0
            self.event_log: deque[dict] = deque(maxlen=30)

    def record_access_burst(
        self,
        action: str,
        segment: Literal["hot_train", "seat_map", "pnr_enquiry", "booking_tx"],
        offsets: list[int],
        op: Literal["R", "W"] = "R",
        dma_bytes: int = 0,
        fp32_cycles: int = 0,
        detail: str = "",
    ) -> dict:
        base = SEGMENT_BASES[segment]
        max_va = (1 << 21) - 4

        with self._lock:
            self.total_portal_events += 1
            l1_hits = 0
            tlb_hits = 0
            burst_cycles = 0
            last_va = base
            last_pa = 0

            for off in offsets:
                vaddr = ((base + off) % (max_va + 1)) & ~0x3
                vm_res = self.vm.translate(vaddr, op=op)
                c_res = self.cache.access(vm_res["physical_address"], op=op)
                if vm_res["tlb_hit"]:
                    tlb_hits += 1
                if c_res["l1_hit"]:
                    l1_hits += 1
                burst_cycles += vm_res["vm_cycles"] + c_res["cycles"]
                last_va = vm_res["virtual_address_hex"]
                last_pa = c_res["address_hex"]

            dma_saved = 0
            if dma_bytes > 0:
                io_res = simulate_io_comparison(IOConfig(transfer_size_bytes=max(128, dma_bytes)))
                dma_saved = io_res["summary"]["max_cpu_cycles_saved_by_dma"]
                self.dma_cycles_saved_total += dma_saved

            self.fp32_alu_cycles_total += fp32_cycles

            entry = {
                "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                "action": action,
                "segment": segment,
                "op": op,
                "accesses": len(offsets),
                "l1_hits": l1_hits,
                "tlb_hits": tlb_hits,
                "dma_saved_cycles": dma_saved,
                "fp32_cycles": fp32_cycles,
                "last_va": last_va,
                "last_pa": last_pa,
                "burst_cycles": burst_cycles,
                "detail": detail,
            }
            self.event_log.appendleft(entry)
            return self._snapshot_unlocked(last_event=entry)

    def _snapshot_unlocked(self, last_event: dict | None = None) -> dict:
        cm = self.cache.get_metrics()
        vm = self.vm.get_metrics()
        return {
            "total_portal_events": self.total_portal_events,
            "total_memory_accesses": cm["total_accesses"],
            "l1_hit_ratio": cm["l1"]["hit_ratio"],
            "l2_hit_ratio": cm["l2"]["hit_ratio"] if cm["l2"] else 0.0,
            "theoretical_amat_cycles": cm["theoretical_amat_cycles"],
            "tlb_hit_rate": vm["tlb_hit_rate"],
            "page_faults": vm["page_faults"],
            "dma_cycles_saved_total": self.dma_cycles_saved_total,
            "fp32_alu_cycles_total": self.fp32_alu_cycles_total,
            "last_event": last_event,
            "recent_events": list(self.event_log),
        }

    def snapshot(self) -> dict:
        with self._lock:
            return self._snapshot_unlocked()


live_coa_monitor = LiveCOAServerMonitor()
