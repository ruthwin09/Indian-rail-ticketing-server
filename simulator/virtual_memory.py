"""Virtual Memory Paging, TLB, and Page Replacement Simulator.

Models:
- Virtual address -> VPN + Page Offset decomposition
- Translation Lookaside Buffer (TLB) with configurable entries, associativity, LRU/FIFO
- Page Table with valid, dirty, referenced bits and PFN mapping
- Page-fault handling with free-frame allocation and FIFO / LRU page replacement
- Physical address generation for downstream L1/L2 cache lookup
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Literal

from simulator.exceptions import InvalidAddressError, InvalidConfigurationError

PagePolicy = Literal["LRU", "FIFO"]


def _is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


@dataclass(frozen=True)
class VirtualMemoryConfig:
    virtual_address_bits: int = 21       # 2 MB VA space
    physical_memory_bytes: int = 262144  # 256 KB RAM (64 frames @ 4 KB)
    page_size_bytes: int = 4096          # 4 KB pages
    tlb_entries: int = 16
    tlb_associativity: int = 16          # default fully-associative TLB
    tlb_policy: PagePolicy = "LRU"
    page_replacement_policy: PagePolicy = "LRU"
    tlb_hit_cycles: int = 1
    page_table_walk_cycles: int = 20
    page_fault_penalty_cycles: int = 5000

    def validate(self) -> None:
        if not (12 <= self.virtual_address_bits <= 32):
            raise InvalidConfigurationError(
                "virtual_address_bits must be between 12 and 32.",
                {"virtual_address_bits": self.virtual_address_bits},
            )
        if not _is_power_of_two(self.page_size_bytes) or self.page_size_bytes < 256:
            raise InvalidConfigurationError(
                "page_size_bytes must be a power of 2 >= 256.",
                {"page_size_bytes": self.page_size_bytes},
            )
        if self.physical_memory_bytes < self.page_size_bytes or (
            self.physical_memory_bytes % self.page_size_bytes != 0
        ):
            raise InvalidConfigurationError(
                "physical_memory_bytes must be a positive multiple of page_size_bytes.",
                {
                    "physical_memory_bytes": self.physical_memory_bytes,
                    "page_size_bytes": self.page_size_bytes,
                },
            )
        if self.tlb_entries < 1 or not _is_power_of_two(self.tlb_entries):
            raise InvalidConfigurationError(
                "tlb_entries must be a positive power of 2.",
                {"tlb_entries": self.tlb_entries},
            )
        if (
            self.tlb_associativity < 1
            or self.tlb_associativity > self.tlb_entries
            or self.tlb_entries % self.tlb_associativity != 0
        ):
            raise InvalidConfigurationError(
                "tlb_associativity must divide tlb_entries.",
                {"tlb_entries": self.tlb_entries, "tlb_associativity": self.tlb_associativity},
            )
        if self.tlb_policy not in ("LRU", "FIFO"):
            raise InvalidConfigurationError("tlb_policy must be LRU or FIFO.")
        if self.page_replacement_policy not in ("LRU", "FIFO"):
            raise InvalidConfigurationError("page_replacement_policy must be LRU or FIFO.")
        if self.tlb_hit_cycles < 1 or self.page_table_walk_cycles < 1 or self.page_fault_penalty_cycles < 1:
            raise InvalidConfigurationError("VM cycle latencies must all be >= 1.")

    @property
    def num_frames(self) -> int:
        return self.physical_memory_bytes // self.page_size_bytes

    @property
    def page_offset_bits(self) -> int:
        return int(math.log2(self.page_size_bytes))

    @property
    def tlb_sets(self) -> int:
        return self.tlb_entries // self.tlb_associativity


@dataclass
class TLBEntry:
    valid: bool = False
    vpn: int = 0
    pfn: int = 0
    dirty: bool = False
    last_used_tick: int = 0
    inserted_tick: int = 0


@dataclass
class PageTableEntry:
    vpn: int
    pfn: int
    valid: bool = True
    dirty: bool = False
    referenced: bool = True
    loaded_tick: int = 0
    last_used_tick: int = 0


class VirtualMemoryManager:
    """Translates virtual addresses via TLB + Page Table with FIFO/LRU page replacement."""

    def __init__(self, config: VirtualMemoryConfig):
        config.validate()
        self.config = config
        self.tick = 0

        self.tlb: list[list[TLBEntry]] = [
            [TLBEntry() for _ in range(config.tlb_associativity)]
            for _ in range(config.tlb_sets)
        ]
        # Page table indexed by VPN; resident frame map indexed by PFN -> VPN
        self.page_table: dict[int, PageTableEntry] = {}
        self.frame_to_vpn: dict[int, int | None] = {
            pfn: None for pfn in range(config.num_frames)
        }

        # Metrics
        self.translations = 0
        self.tlb_hits = 0
        self.tlb_misses = 0
        self.page_table_hits = 0
        self.page_faults = 0
        self.page_evictions = 0
        self.dirty_page_swaps = 0
        self.total_vm_cycles = 0

    def _tlb_set_index(self, vpn: int) -> int:
        return vpn % self.config.tlb_sets

    def _invalidate_tlb_vpn(self, vpn: int) -> None:
        s_idx = self._tlb_set_index(vpn)
        for entry in self.tlb[s_idx]:
            if entry.valid and entry.vpn == vpn:
                entry.valid = False

    def _insert_tlb(self, vpn: int, pfn: int, dirty: bool) -> None:
        s_idx = self._tlb_set_index(vpn)
        tlb_set = self.tlb[s_idx]

        # Check if already present
        for entry in tlb_set:
            if entry.valid and entry.vpn == vpn:
                entry.pfn = pfn
                entry.dirty = dirty
                entry.last_used_tick = self.tick
                return

        # Choose free or victim slot
        victim_idx = None
        for idx, entry in enumerate(tlb_set):
            if not entry.valid:
                victim_idx = idx
                break

        if victim_idx is None:
            if self.config.tlb_policy == "LRU":
                victim_idx = min(range(len(tlb_set)), key=lambda i: tlb_set[i].last_used_tick)
            else:
                victim_idx = min(range(len(tlb_set)), key=lambda i: tlb_set[i].inserted_tick)

        tlb_set[victim_idx] = TLBEntry(
            valid=True,
            vpn=vpn,
            pfn=pfn,
            dirty=dirty,
            last_used_tick=self.tick,
            inserted_tick=self.tick,
        )

    def _allocate_or_evict_frame(self) -> tuple[int, bool]:
        """Return (pfn, swapped_dirty_victim)."""
        for pfn, mapped_vpn in self.frame_to_vpn.items():
            if mapped_vpn is None:
                return pfn, False

        # All physical frames occupied -> run FIFO or LRU replacement
        resident_entries = [
            pte for pte in self.page_table.values() if pte.valid
        ]
        if self.config.page_replacement_policy == "LRU":
            victim_pte = min(resident_entries, key=lambda p: p.last_used_tick)
        else:
            victim_pte = min(resident_entries, key=lambda p: p.loaded_tick)

        victim_pfn = victim_pte.pfn
        victim_vpn = victim_pte.vpn
        swapped_dirty = victim_pte.dirty

        victim_pte.valid = False
        self._invalidate_tlb_vpn(victim_vpn)
        self.frame_to_vpn[victim_pfn] = None
        self.page_evictions += 1
        if swapped_dirty:
            self.dirty_page_swaps += 1

        return victim_pfn, swapped_dirty

    def translate(self, virtual_address: int, op: Literal["R", "W"] = "R") -> dict:
        """Translate a virtual address into a physical address."""
        max_va = (1 << self.config.virtual_address_bits) - 1
        if virtual_address < 0 or virtual_address > max_va:
            raise InvalidAddressError(
                f"Virtual address {hex(virtual_address)} outside {self.config.virtual_address_bits}-bit VA space.",
                address=virtual_address,
                details={"max_virtual_address": hex(max_va)},
            )

        self.tick += 1
        self.translations += 1

        offset_bits = self.config.page_offset_bits
        page_offset = virtual_address & ((1 << offset_bits) - 1)
        vpn = virtual_address >> offset_bits

        cycles = self.config.tlb_hit_cycles
        tlb_hit = False
        page_fault = False
        dirty_swap_out = False

        # 1. Probe TLB
        s_idx = self._tlb_set_index(vpn)
        pfn: int | None = None
        for entry in self.tlb[s_idx]:
            if entry.valid and entry.vpn == vpn:
                tlb_hit = True
                pfn = entry.pfn
                entry.last_used_tick = self.tick
                if op == "W":
                    entry.dirty = True
                break

        if tlb_hit and pfn is not None:
            self.tlb_hits += 1
            pte = self.page_table[vpn]
            pte.last_used_tick = self.tick
            pte.referenced = True
            if op == "W":
                pte.dirty = True
        else:
            # 2. TLB Miss -> Page Table Walk
            self.tlb_misses += 1
            cycles += self.config.page_table_walk_cycles
            pte = self.page_table.get(vpn)

            if pte is not None and pte.valid:
                self.page_table_hits += 1
                pfn = pte.pfn
                pte.last_used_tick = self.tick
                pte.referenced = True
                if op == "W":
                    pte.dirty = True
            else:
                # 3. Page Fault -> Handle swap / frame allocation
                page_fault = True
                self.page_faults += 1
                cycles += self.config.page_fault_penalty_cycles
                pfn, dirty_swap_out = self._allocate_or_evict_frame()
                if dirty_swap_out:
                    cycles += self.config.page_fault_penalty_cycles

                new_pte = PageTableEntry(
                    vpn=vpn,
                    pfn=pfn,
                    valid=True,
                    dirty=(op == "W"),
                    referenced=True,
                    loaded_tick=self.tick,
                    last_used_tick=self.tick,
                )
                self.page_table[vpn] = new_pte
                self.frame_to_vpn[pfn] = vpn

            self._insert_tlb(vpn, pfn, dirty=(op == "W"))

        physical_address = (pfn << offset_bits) | page_offset
        self.total_vm_cycles += cycles

        return {
            "virtual_address": virtual_address,
            "virtual_address_hex": f"0x{virtual_address:06X}",
            "physical_address": physical_address,
            "physical_address_hex": f"0x{physical_address:06X}",
            "vpn": vpn,
            "pfn": pfn,
            "page_offset": page_offset,
            "tlb_hit": tlb_hit,
            "page_fault": page_fault,
            "dirty_swap_out": dirty_swap_out,
            "vm_cycles": cycles,
        }

    def get_metrics(self) -> dict:
        tlb_hit_rate = (self.tlb_hits / self.translations) if self.translations else 0.0
        page_fault_rate = (self.page_faults / self.translations) if self.translations else 0.0
        resident_pages = sum(1 for p in self.page_table.values() if p.valid)
        return {
            "translations": self.translations,
            "tlb_entries": self.config.tlb_entries,
            "tlb_associativity": self.config.tlb_associativity,
            "tlb_policy": self.config.tlb_policy,
            "page_size_bytes": self.config.page_size_bytes,
            "physical_frames": self.config.num_frames,
            "resident_pages": resident_pages,
            "page_replacement_policy": self.config.page_replacement_policy,
            "tlb_hits": self.tlb_hits,
            "tlb_misses": self.tlb_misses,
            "tlb_hit_rate": round(tlb_hit_rate, 6),
            "page_table_hits": self.page_table_hits,
            "page_faults": self.page_faults,
            "page_fault_rate": round(page_fault_rate, 6),
            "page_evictions": self.page_evictions,
            "dirty_page_swaps": self.dirty_page_swaps,
            "total_vm_cycles": self.total_vm_cycles,
            "avg_vm_cycles": round(self.total_vm_cycles / max(1, self.translations), 4),
        }

    def snapshot_state(self, max_pages: int = 32) -> dict:
        tlb_rows = []
        for s_idx, tlb_set in enumerate(self.tlb):
            for w_idx, e in enumerate(tlb_set):
                tlb_rows.append(
                    {
                        "set": s_idx,
                        "way": w_idx,
                        "valid": e.valid,
                        "vpn_hex": f"0x{e.vpn:X}" if e.valid else "-",
                        "pfn": e.pfn if e.valid else "-",
                        "dirty": e.dirty,
                        "last_used_tick": e.last_used_tick,
                    }
                )

        pt_rows = [
            {
                "vpn_hex": f"0x{pte.vpn:X}",
                "pfn": pte.pfn if pte.valid else "-",
                "valid": pte.valid,
                "dirty": pte.dirty,
                "referenced": pte.referenced,
                "loaded_tick": pte.loaded_tick,
                "last_used_tick": pte.last_used_tick,
            }
            for pte in sorted(self.page_table.values(), key=lambda p: p.vpn)[:max_pages]
        ]

        return {"tlb": tlb_rows, "page_table": pt_rows}
