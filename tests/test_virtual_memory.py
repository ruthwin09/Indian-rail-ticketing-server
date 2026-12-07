import pytest

from simulator.exceptions import InvalidAddressError, InvalidConfigurationError
from simulator.virtual_memory import VirtualMemoryConfig, VirtualMemoryManager


def test_vm_tlb_and_page_fault_replacement():
    # 2 physical frames -> 3 distinct pages force eviction
    vm = VirtualMemoryManager(
        VirtualMemoryConfig(
            virtual_address_bits=16,
            physical_memory_bytes=8192,
            page_size_bytes=4096,
            tlb_entries=4,
            tlb_associativity=4,
            page_replacement_policy="LRU",
        )
    )

    r1 = vm.translate(0x0000, "R")
    assert r1["tlb_hit"] is False and r1["page_fault"] is True

    r2 = vm.translate(0x0010, "R")  # Same page 0 -> TLB hit!
    assert r2["tlb_hit"] is True and r2["page_fault"] is False

    vm.translate(0x1000, "W")  # Page 1 (dirty)
    vm.translate(0x2000, "R")  # Page 2 -> evicts Page 0 (LRU)

    m = vm.get_metrics()
    assert m["page_faults"] == 3
    assert m["page_evictions"] == 1
    assert m["tlb_hits"] == 1


def test_vm_invalid_address_and_config():
    vm = VirtualMemoryManager(VirtualMemoryConfig(virtual_address_bits=16))
    with pytest.raises(InvalidAddressError):
        vm.translate(0x20000, "R")
    with pytest.raises(InvalidConfigurationError):
        VirtualMemoryConfig(physical_memory_bytes=2048, page_size_bytes=4096).validate()
