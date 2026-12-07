import pytest

from simulator.cache import CacheHierarchy, CacheHierarchyConfig, CacheLevel, CacheLevelConfig
from simulator.exceptions import InvalidAddressError, InvalidConfigurationError


def test_cache_3cs_and_associativity_reduces_conflicts():
    # Two addresses mapping to Set 0 in direct-mapped (size=256, block=64 -> 4 sets)
    # Addr 0x0000 and 0x0100 both map to set 0
    trace = [0x0000, 0x0100, 0x0000, 0x0100]

    dm = CacheLevel(CacheLevelConfig(name="L1", size_bytes=256, block_size_bytes=64, associativity=1))
    for a in trace:
        if not dm.probe(a, "R")["hit"]:
            dm.install_block(a)
    dm_m = dm.get_metrics()
    assert dm_m["compulsory_misses"] == 2
    assert dm_m["conflict_misses"] == 2
    assert dm_m["hits"] == 0

    sa2 = CacheLevel(CacheLevelConfig(name="L1", size_bytes=256, block_size_bytes=64, associativity=2))
    for a in trace:
        if not sa2.probe(a, "R")["hit"]:
            sa2.install_block(a)
    sa_m = sa2.get_metrics()
    assert sa_m["compulsory_misses"] == 2
    assert sa_m["conflict_misses"] == 0
    assert sa_m["hits"] == 2


def test_write_back_vs_write_through_traffic():
    wb_cfg = CacheHierarchyConfig(
        l1=CacheLevelConfig(size_bytes=128, block_size_bytes=64, associativity=1, write_policy="write-back"),
        l2=None,
    )
    wb = CacheHierarchy(wb_cfg)
    for _ in range(5):
        wb.access(0x0000, "W")
    assert wb.main_memory_writes == 0  # Dirty stays in L1 until eviction
    wb.access(0x0080, "R")  # Evicts dirty set 0 block
    assert wb.main_memory_writes == 1

    wt_cfg = CacheHierarchyConfig(
        l1=CacheLevelConfig(size_bytes=128, block_size_bytes=64, associativity=1, write_policy="write-through"),
        l2=None,
    )
    wt = CacheHierarchy(wt_cfg)
    for _ in range(5):
        wt.access(0x0000, "W")
    assert wt.main_memory_writes == 5


def test_cache_hierarchy_amat_and_exceptions():
    hier = CacheHierarchy(CacheHierarchyConfig())
    hier.access(0x1000, "R")
    hier.access(0x1004, "R")  # same 64B line -> L1 hit
    m = hier.get_metrics()
    assert m["l1"]["hits"] == 1
    assert m["l1"]["misses"] == 1
    assert m["theoretical_amat_cycles"] > 1.0

    with pytest.raises(InvalidConfigurationError):
        CacheLevelConfig(size_bytes=3000).validate()
    with pytest.raises(InvalidAddressError):
        hier.l1.decode_address(-4)
