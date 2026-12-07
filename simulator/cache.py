"""Multi-level set-associative cache hierarchy simulator (L1, L2, Main Memory).

Supports:
- Direct-mapped (assoc=1), N-way set-associative, and Fully-associative (assoc=num_blocks)
- Replacement policies: LRU, FIFO, Random
- Write policies: Write-Back (with dirty bit tracking) and Write-Through
- Textbook Hill & Smith 3Cs miss classification (Compulsory, Capacity, Conflict)
- Theoretical and cycle-accurate Average Memory Access Time (AMAT)
- Live cache-line matrix inspection & address bit-field decoding
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import asdict, dataclass, field
import math
import random
from typing import Literal

from simulator.exceptions import InvalidAddressError, InvalidConfigurationError

ReplacementPolicy = Literal["LRU", "FIFO", "Random"]
WritePolicy = Literal["write-back", "write-through"]


def _is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


@dataclass(frozen=True)
class CacheLevelConfig:
    """Configuration for a single cache level (L1 or L2)."""

    name: str = "L1"
    size_bytes: int = 4096          # 4 KB default
    block_size_bytes: int = 64      # 64 B cache line
    associativity: int = 4          # 4-way set-associative
    replacement_policy: ReplacementPolicy = "LRU"
    write_policy: WritePolicy = "write-back"
    hit_latency_cycles: int = 1

    def validate(self) -> None:
        if not _is_power_of_two(self.size_bytes):
            raise InvalidConfigurationError(
                f"{self.name} size_bytes ({self.size_bytes}) must be a positive power of 2.",
                {"level": self.name, "size_bytes": self.size_bytes},
            )
        if not _is_power_of_two(self.block_size_bytes):
            raise InvalidConfigurationError(
                f"{self.name} block_size_bytes ({self.block_size_bytes}) must be a positive power of 2.",
                {"level": self.name, "block_size_bytes": self.block_size_bytes},
            )
        if self.block_size_bytes > self.size_bytes:
            raise InvalidConfigurationError(
                f"{self.name} block_size_bytes ({self.block_size_bytes}) cannot exceed size_bytes ({self.size_bytes}).",
                {"level": self.name},
            )
        total_blocks = self.size_bytes // self.block_size_bytes
        if not (1 <= self.associativity <= total_blocks) or (total_blocks % self.associativity != 0):
            raise InvalidConfigurationError(
                f"{self.name} associativity ({self.associativity}) must divide total blocks ({total_blocks}).",
                {"level": self.name, "associativity": self.associativity, "total_blocks": total_blocks},
            )
        if self.replacement_policy not in ("LRU", "FIFO", "Random"):
            raise InvalidConfigurationError(
                f"{self.name} replacement_policy '{self.replacement_policy}' must be LRU, FIFO, or Random.",
                {"level": self.name, "replacement_policy": self.replacement_policy},
            )
        if self.write_policy not in ("write-back", "write-through"):
            raise InvalidConfigurationError(
                f"{self.name} write_policy '{self.write_policy}' must be write-back or write-through.",
                {"level": self.name, "write_policy": self.write_policy},
            )
        if self.hit_latency_cycles < 1:
            raise InvalidConfigurationError(
                f"{self.name} hit_latency_cycles must be >= 1.",
                {"level": self.name, "hit_latency_cycles": self.hit_latency_cycles},
            )

    @property
    def num_blocks(self) -> int:
        return self.size_bytes // self.block_size_bytes

    @property
    def num_sets(self) -> int:
        return self.num_blocks // self.associativity

    @property
    def offset_bits(self) -> int:
        return int(math.log2(self.block_size_bytes))

    @property
    def index_bits(self) -> int:
        return int(math.log2(self.num_sets)) if self.num_sets > 1 else 0

    @property
    def mapping_type(self) -> str:
        if self.associativity == 1:
            return "Direct-Mapped"
        if self.associativity == self.num_blocks:
            return "Fully-Associative"
        return f"{self.associativity}-Way Set-Associative"


@dataclass
class CacheLine:
    """Represents a single cache line inside a set."""

    valid: bool = False
    dirty: bool = False
    tag: int = 0
    block_addr: int = 0
    last_used_tick: int = 0
    inserted_tick: int = 0


@dataclass
class CacheLevelStats:
    accesses: int = 0
    reads: int = 0
    writes: int = 0
    hits: int = 0
    misses: int = 0
    compulsory_misses: int = 0
    capacity_misses: int = 0
    conflict_misses: int = 0
    evictions: int = 0
    write_backs: int = 0
    write_throughs: int = 0


class CacheLevel:
    """Single configurable cache level with 3Cs classification."""

    def __init__(self, config: CacheLevelConfig, address_bits: int = 32, seed: int = 42):
        config.validate()
        self.config = config
        self.address_bits = address_bits
        self.rng = random.Random(seed)
        self.tick = 0

        self.sets: list[list[CacheLine]] = [
            [CacheLine() for _ in range(config.associativity)]
            for _ in range(config.num_sets)
        ]
        self.stats = CacheLevelStats()
        self._seen_blocks: set[int] = set()
        # Fully-associative LRU shadow cache of equal block count for 3Cs Capacity vs Conflict
        self._fa_shadow: OrderedDict[int, bool] = OrderedDict()

    def decode_address(self, address: int) -> dict:
        if address < 0 or address >= (1 << self.address_bits):
            raise InvalidAddressError(
                f"Address {hex(address)} out of {self.address_bits}-bit address space.",
                address=address,
                details={"address_bits": self.address_bits},
            )
        offset_bits = self.config.offset_bits
        index_bits = self.config.index_bits
        tag_bits = max(1, self.address_bits - offset_bits - index_bits)

        block_offset = address & ((1 << offset_bits) - 1)
        block_addr = address >> offset_bits
        set_index = block_addr & ((1 << index_bits) - 1) if index_bits > 0 else 0
        tag = block_addr >> index_bits

        return {
            "address": address,
            "address_hex": f"0x{address:08X}",
            "block_addr": block_addr,
            "tag": tag,
            "tag_hex": f"0x{tag:X}",
            "set_index": set_index,
            "block_offset": block_offset,
            "bit_widths": {
                "tag_bits": tag_bits,
                "index_bits": index_bits,
                "offset_bits": offset_bits,
            },
        }

    def _classify_miss(self, block_addr: int) -> str:
        if block_addr not in self._seen_blocks:
            return "compulsory"
        if block_addr in self._fa_shadow:
            return "conflict"
        return "capacity"

    def _touch_shadow(self, block_addr: int) -> None:
        self._seen_blocks.add(block_addr)
        if block_addr in self._fa_shadow:
            self._fa_shadow.move_to_end(block_addr)
        else:
            if len(self._fa_shadow) >= self.config.num_blocks:
                self._fa_shadow.popitem(last=False)
            self._fa_shadow[block_addr] = True

    def _select_victim(self, cache_set: list[CacheLine]) -> int:
        for idx, line in enumerate(cache_set):
            if not line.valid:
                return idx
        policy = self.config.replacement_policy
        if policy == "LRU":
            return min(range(len(cache_set)), key=lambda i: cache_set[i].last_used_tick)
        if policy == "FIFO":
            return min(range(len(cache_set)), key=lambda i: cache_set[i].inserted_tick)
        return self.rng.randrange(len(cache_set))

    def probe(self, address: int, op: Literal["R", "W"]) -> dict:
        """Probe this cache level without allocating on miss.

        Returns hit/miss status and decoded fields. Updates stats on hit;
        call `install_block` when filling on miss.
        """
        self.tick += 1
        decoded = self.decode_address(address)
        set_idx = decoded["set_index"]
        tag = decoded["tag"]
        block_addr = decoded["block_addr"]
        cache_set = self.sets[set_idx]

        self.stats.accesses += 1
        if op == "R":
            self.stats.reads += 1
        else:
            self.stats.writes += 1

        for way_idx, line in enumerate(cache_set):
            if line.valid and line.tag == tag:
                line.last_used_tick = self.tick
                self.stats.hits += 1
                self._touch_shadow(block_addr)

                write_through_needed = False
                if op == "W":
                    if self.config.write_policy == "write-back":
                        line.dirty = True
                    else:
                        self.stats.write_throughs += 1
                        write_through_needed = True

                return {
                    "hit": True,
                    "way": way_idx,
                    "miss_type": None,
                    "write_through_needed": write_through_needed,
                    **decoded,
                }

        # Cache miss
        self.stats.misses += 1
        miss_type = self._classify_miss(block_addr)
        if miss_type == "compulsory":
            self.stats.compulsory_misses += 1
        elif miss_type == "capacity":
            self.stats.capacity_misses += 1
        else:
            self.stats.conflict_misses += 1

        self._touch_shadow(block_addr)
        return {
            "hit": False,
            "way": None,
            "miss_type": miss_type,
            "write_through_needed": False,
            **decoded,
        }

    def install_block(self, address: int, dirty: bool = False) -> dict:
        """Install a block into this cache level, evicting a victim if set is full."""
        decoded = self.decode_address(address)
        set_idx = decoded["set_index"]
        tag = decoded["tag"]
        block_addr = decoded["block_addr"]
        cache_set = self.sets[set_idx]

        # If block already present (e.g. concurrent fill / write-back), update it
        for way_idx, line in enumerate(cache_set):
            if line.valid and line.tag == tag:
                line.last_used_tick = self.tick
                if dirty and self.config.write_policy == "write-back":
                    line.dirty = True
                return {"evicted": False, "evicted_dirty": False, "evicted_address": None, "way": way_idx}

        victim_idx = self._select_victim(cache_set)
        victim = cache_set[victim_idx]
        evicted = victim.valid
        evicted_dirty = victim.valid and victim.dirty and self.config.write_policy == "write-back"
        evicted_address = (victim.block_addr << self.config.offset_bits) if evicted else None

        if evicted:
            self.stats.evictions += 1
        if evicted_dirty:
            self.stats.write_backs += 1

        cache_set[victim_idx] = CacheLine(
            valid=True,
            dirty=dirty and self.config.write_policy == "write-back",
            tag=tag,
            block_addr=block_addr,
            last_used_tick=self.tick,
            inserted_tick=self.tick,
        )

        return {
            "evicted": evicted,
            "evicted_dirty": evicted_dirty,
            "evicted_address": evicted_address,
            "way": victim_idx,
        }

    def get_metrics(self) -> dict:
        acc = self.stats.accesses
        hit_ratio = (self.stats.hits / acc) if acc else 0.0
        miss_ratio = (self.stats.misses / acc) if acc else 0.0
        return {
            "level": self.config.name,
            "mapping_type": self.config.mapping_type,
            "size_bytes": self.config.size_bytes,
            "block_size_bytes": self.config.block_size_bytes,
            "associativity": self.config.associativity,
            "num_sets": self.config.num_sets,
            "replacement_policy": self.config.replacement_policy,
            "write_policy": self.config.write_policy,
            "hit_latency_cycles": self.config.hit_latency_cycles,
            "accesses": acc,
            "reads": self.stats.reads,
            "writes": self.stats.writes,
            "hits": self.stats.hits,
            "misses": self.stats.misses,
            "hit_ratio": round(hit_ratio, 6),
            "miss_ratio": round(miss_ratio, 6),
            "compulsory_misses": self.stats.compulsory_misses,
            "capacity_misses": self.stats.capacity_misses,
            "conflict_misses": self.stats.conflict_misses,
            "evictions": self.stats.evictions,
            "write_backs": self.stats.write_backs,
            "write_throughs": self.stats.write_throughs,
        }

    def snapshot_sets(self, max_sets: int = 32) -> list[dict]:
        """Return an inspectable view of cache sets and lines for UI visualization."""
        out = []
        for s_idx, cache_set in enumerate(self.sets[:max_sets]):
            out.append(
                {
                    "set_index": s_idx,
                    "ways": [
                        {
                            "way": w_idx,
                            "valid": line.valid,
                            "dirty": line.dirty,
                            "tag_hex": f"0x{line.tag:X}" if line.valid else "-",
                            "block_addr_hex": f"0x{line.block_addr << self.config.offset_bits:06X}"
                            if line.valid
                            else "-",
                            "last_used_tick": line.last_used_tick,
                        }
                        for w_idx, line in enumerate(cache_set)
                    ],
                }
            )
        return out


@dataclass
class CacheHierarchyConfig:
    """Configuration for a complete L1 + L2 + Main Memory hierarchy."""

    l1: CacheLevelConfig = field(
        default_factory=lambda: CacheLevelConfig(
            name="L1", size_bytes=2048, block_size_bytes=64, associativity=4, hit_latency_cycles=1
        )
    )
    l2: CacheLevelConfig | None = field(
        default_factory=lambda: CacheLevelConfig(
            name="L2", size_bytes=16384, block_size_bytes=64, associativity=8, hit_latency_cycles=10
        )
    )
    main_memory_latency_cycles: int = 100
    address_bits: int = 24
    seed: int = 42

    def validate(self) -> None:
        self.l1.validate()
        if self.l2 is not None:
            self.l2.validate()
            if self.l2.size_bytes < self.l1.size_bytes:
                raise InvalidConfigurationError(
                    "L2 size_bytes must be >= L1 size_bytes.",
                    {"l1_size": self.l1.size_bytes, "l2_size": self.l2.size_bytes},
                )
        if self.main_memory_latency_cycles < 1:
            raise InvalidConfigurationError("main_memory_latency_cycles must be >= 1.")


class CacheHierarchy:
    """Simulates L1 -> L2 -> Main Memory hierarchy and computes AMAT."""

    def __init__(self, config: CacheHierarchyConfig):
        config.validate()
        self.config = config
        self.l1 = CacheLevel(config.l1, address_bits=config.address_bits, seed=config.seed)
        self.l2 = (
            CacheLevel(config.l2, address_bits=config.address_bits, seed=config.seed + 1)
            if config.l2 is not None
            else None
        )
        self.total_accesses = 0
        self.total_memory_cycles = 0
        self.main_memory_reads = 0
        self.main_memory_writes = 0

    def access(self, address: int, op: Literal["R", "W"] = "R") -> dict:
        """Execute one memory access through L1 -> L2 -> Main Memory."""
        self.total_accesses += 1
        cycles = self.l1.config.hit_latency_cycles
        resolved_at = "L1"

        l1_res = self.l1.probe(address, op)
        if l1_res["hit"]:
            if l1_res["write_through_needed"]:
                # Write-through propagates to L2 (or main memory if L2 disabled)
                if self.l2 is not None:
                    cycles += self.l2.config.hit_latency_cycles
                    l2_wt = self.l2.probe(address, "W")
                    if not l2_wt["hit"]:
                        self.l2.install_block(address, dirty=(self.l2.config.write_policy == "write-back"))
                        self.main_memory_reads += 1
                        cycles += self.config.main_memory_latency_cycles
                    elif l2_wt["write_through_needed"]:
                        self.main_memory_writes += 1
                        cycles += self.config.main_memory_latency_cycles
                else:
                    self.main_memory_writes += 1
                    cycles += self.config.main_memory_latency_cycles
            self.total_memory_cycles += cycles
            return {
                "address": address,
                "address_hex": l1_res["address_hex"],
                "op": op,
                "resolved_at": resolved_at,
                "l1_hit": True,
                "l2_hit": None,
                "l1_miss_type": None,
                "l2_miss_type": None,
                "cycles": cycles,
                "l1_decoded": l1_res,
            }

        # L1 Miss -> check L2 or Main Memory
        l2_hit = None
        l2_miss_type = None

        if self.l2 is not None:
            cycles += self.l2.config.hit_latency_cycles
            l2_res = self.l2.probe(address, "R")  # fetch block for L1 fill
            l2_hit = l2_res["hit"]
            l2_miss_type = l2_res["miss_type"]

            if l2_hit:
                resolved_at = "L2"
                if op == "W" and self.l1.config.write_policy == "write-through":
                    self.l2.stats.write_throughs += 1
                    if self.l2.config.write_policy == "write-through":
                        self.main_memory_writes += 1
                        cycles += self.config.main_memory_latency_cycles
                    else:
                        # Mark dirty in L2
                        self.l2.install_block(address, dirty=True)
            else:
                resolved_at = "MainMemory"
                self.main_memory_reads += 1
                cycles += self.config.main_memory_latency_cycles
                l2_fill = self.l2.install_block(
                    address,
                    dirty=(op == "W" and self.l1.config.write_policy == "write-through" and self.l2.config.write_policy == "write-back"),
                )
                if l2_fill["evicted_dirty"]:
                    self.main_memory_writes += 1
                    cycles += self.config.main_memory_latency_cycles
                if op == "W" and self.l1.config.write_policy == "write-through" and self.l2.config.write_policy == "write-through":
                    self.main_memory_writes += 1
                    cycles += self.config.main_memory_latency_cycles
        else:
            resolved_at = "MainMemory"
            self.main_memory_reads += 1
            cycles += self.config.main_memory_latency_cycles
            if op == "W" and self.l1.config.write_policy == "write-through":
                self.main_memory_writes += 1
                cycles += self.config.main_memory_latency_cycles

        # Install into L1; propagate dirty eviction if L1 is write-back
        l1_fill = self.l1.install_block(
            address,
            dirty=(op == "W" and self.l1.config.write_policy == "write-back"),
        )
        if l1_fill["evicted_dirty"] and l1_fill["evicted_address"] is not None:
            if self.l2 is not None:
                wb_res = self.l2.probe(l1_fill["evicted_address"], "W")
                if not wb_res["hit"]:
                    ev2 = self.l2.install_block(l1_fill["evicted_address"], dirty=True)
                    if ev2["evicted_dirty"]:
                        self.main_memory_writes += 1
                        cycles += self.config.main_memory_latency_cycles
                elif wb_res["write_through_needed"]:
                    self.main_memory_writes += 1
                    cycles += self.config.main_memory_latency_cycles
            else:
                self.main_memory_writes += 1
                cycles += self.config.main_memory_latency_cycles

        self.total_memory_cycles += cycles
        return {
            "address": address,
            "address_hex": l1_res["address_hex"],
            "op": op,
            "resolved_at": resolved_at,
            "l1_hit": False,
            "l2_hit": l2_hit,
            "l1_miss_type": l1_res["miss_type"],
            "l2_miss_type": l2_miss_type,
            "cycles": cycles,
            "l1_decoded": l1_res,
        }

    def get_metrics(self) -> dict:
        l1_m = self.l1.get_metrics()
        l2_m = self.l2.get_metrics() if self.l2 is not None else None

        l1_hit_time = self.l1.config.hit_latency_cycles
        l1_miss_rate = l1_m["miss_ratio"]

        if self.l2 is not None and l2_m is not None:
            l2_hit_time = self.l2.config.hit_latency_cycles
            l2_miss_rate = l2_m["miss_ratio"]
            theoretical_amat = l1_hit_time + l1_miss_rate * (
                l2_hit_time + l2_miss_rate * self.config.main_memory_latency_cycles
            )
            global_miss_rate = l1_miss_rate * l2_miss_rate
        else:
            theoretical_amat = l1_hit_time + l1_miss_rate * self.config.main_memory_latency_cycles
            global_miss_rate = l1_miss_rate

        effective_amat = (
            self.total_memory_cycles / self.total_accesses if self.total_accesses else 0.0
        )

        return {
            "total_accesses": self.total_accesses,
            "total_memory_cycles": self.total_memory_cycles,
            "theoretical_amat_cycles": round(theoretical_amat, 4),
            "effective_amat_cycles": round(effective_amat, 4),
            "global_hit_ratio": round(1.0 - global_miss_rate, 6),
            "global_miss_ratio": round(global_miss_rate, 6),
            "main_memory_reads": self.main_memory_reads,
            "main_memory_writes": self.main_memory_writes,
            "l1": l1_m,
            "l2": l2_m,
        }
