"""I/O Interfacing and DMA Controller Simulator for Rail Server Storage Access.

Models and compares four I/O data-transfer strategies for persisting PNR logs,
loading train schedules, and flushing dirty seat-map pages to NVMe/Disk storage:
1. Programmed I/O (PIO) - busy-wait polling
2. Interrupt-Driven I/O - per-chunk IRQ & ISR context switching
3. DMA Burst Mode - single bus-grant block transfer + 1 completion IRQ
4. DMA Cycle-Stealing Mode - interleaved 1-cycle bus steals + 1 completion IRQ
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from simulator.exceptions import InvalidConfigurationError


@dataclass(frozen=True)
class IOConfig:
    transfer_size_bytes: int = 4096      # e.g. 4 KB seat-map page or PNR batch
    word_size_bytes: int = 4             # 32-bit bus width
    interrupt_block_bytes: int = 64      # chunk size per IRQ in Interrupt-Driven I/O
    cpu_clock_ghz: float = 2.5
    device_latency_cycles: int = 20      # storage controller prep latency per chunk/word
    poll_loop_cycles: int = 8            # CPU cycles per PIO status-register poll iteration
    cpu_copy_cycles_per_word: int = 2
    isr_overhead_cycles: int = 45        # Interrupt vector + register save/restore
    dma_setup_cycles: int = 24           # CPU cycles to program SAR, DAR, BCR, CTRL
    dma_bus_cycles_per_word: int = 1
    dma_completion_irq_cycles: int = 30

    def validate(self) -> None:
        if self.transfer_size_bytes < 4 or (self.transfer_size_bytes % self.word_size_bytes != 0):
            raise InvalidConfigurationError(
                "transfer_size_bytes must be >= 4 and a multiple of word_size_bytes.",
                {"transfer_size_bytes": self.transfer_size_bytes, "word_size_bytes": self.word_size_bytes},
            )
        if self.word_size_bytes not in (1, 2, 4, 8):
            raise InvalidConfigurationError("word_size_bytes must be 1, 2, 4, or 8.")
        if self.interrupt_block_bytes < self.word_size_bytes or (
            self.transfer_size_bytes % self.interrupt_block_bytes != 0
        ):
            raise InvalidConfigurationError(
                "interrupt_block_bytes must be >= word_size_bytes and divide transfer_size_bytes."
            )
        if self.cpu_clock_ghz <= 0:
            raise InvalidConfigurationError("cpu_clock_ghz must be > 0.")


def _throughput_mbps(transfer_bytes: int, total_cycles: int, clock_ghz: float) -> float:
    if total_cycles <= 0:
        return 0.0
    seconds = total_cycles / (clock_ghz * 1e9)
    return round((transfer_bytes / (1024 * 1024)) / seconds, 2)


def simulate_io_comparison(config: IOConfig) -> dict:
    """Run all 4 I/O interfacing modes on the same storage transfer and compare."""
    config.validate()

    num_words = config.transfer_size_bytes // config.word_size_bytes
    words_per_irq_chunk = config.interrupt_block_bytes // config.word_size_bytes
    num_irq_chunks = config.transfer_size_bytes // config.interrupt_block_bytes

    # 1. Programmed I/O (PIO)
    # For every word/chunk, CPU waits in polling loop while device prepares data, then copies word
    pio_polls_per_chunk = max(1, config.device_latency_cycles // config.poll_loop_cycles)
    pio_poll_cycles = num_irq_chunks * pio_polls_per_chunk * config.poll_loop_cycles
    pio_copy_cycles = num_words * config.cpu_copy_cycles_per_word
    pio_total_cycles = config.dma_setup_cycles // 2 + pio_poll_cycles + pio_copy_cycles
    pio_cpu_busy = pio_total_cycles  # CPU is 100% tied up

    # 2. Interrupt-Driven I/O
    # CPU issues command, runs useful ticket work during device latency, handles ISR per chunk
    irq_setup = config.dma_setup_cycles // 2
    irq_isr_cycles = num_irq_chunks * (
        config.isr_overhead_cycles + words_per_irq_chunk * config.cpu_copy_cycles_per_word
    )
    irq_device_wait = num_irq_chunks * config.device_latency_cycles
    irq_total_cycles = irq_setup + irq_device_wait + irq_isr_cycles
    irq_cpu_busy = irq_setup + irq_isr_cycles

    # 3. DMA - Burst Mode
    # CPU programs DMA descriptor, DMA acquires bus for contiguous burst, raises 1 completion IRQ
    dma_burst_xfer_cycles = num_words * config.dma_bus_cycles_per_word
    dma_burst_total_cycles = (
        config.dma_setup_cycles
        + config.device_latency_cycles
        + dma_burst_xfer_cycles
        + config.dma_completion_irq_cycles
    )
    # During burst hold, CPU cannot access memory bus (stalled if needing RAM; setup + IRQ are direct CPU work)
    dma_burst_cpu_busy = config.dma_setup_cycles + config.dma_completion_irq_cycles
    dma_burst_bus_hold = dma_burst_xfer_cycles

    # 4. DMA - Cycle-Stealing Mode
    # DMA steals 1 bus cycle per word interleaved with CPU instructions (~1.5x wall duration, minimal stall)
    dma_cs_steal_cycles = num_words * config.dma_bus_cycles_per_word
    dma_cs_total_cycles = (
        config.dma_setup_cycles
        + config.device_latency_cycles
        + (dma_cs_steal_cycles * 2)  # interleaved 1 CPU cycle : 1 DMA stolen cycle
        + config.dma_completion_irq_cycles
    )
    dma_cs_cpu_busy = config.dma_setup_cycles + config.dma_completion_irq_cycles
    dma_cs_cpu_stalled = dma_cs_steal_cycles

    modes = [
        {
            "mode": "programmed_io",
            "label": "Programmed I/O (PIO)",
            "total_transfer_cycles": pio_total_cycles,
            "cpu_busy_cycles": pio_cpu_busy,
            "cpu_stall_cycles": 0,
            "cpu_free_cycles": max(0, pio_total_cycles - pio_cpu_busy),
            "cpu_overhead_pct": 100.0,
            "interrupt_count": 0,
            "cpu_cycles_saved_vs_pio": 0,
            "throughput_mbps": _throughput_mbps(config.transfer_size_bytes, pio_total_cycles, config.cpu_clock_ghz),
            "timeline": [
                {"phase": "Setup", "cycles": config.dma_setup_cycles // 2, "actor": "CPU"},
                {"phase": "Busy-Wait Polling", "cycles": pio_poll_cycles, "actor": "CPU_POLL"},
                {"phase": "Word Copy", "cycles": pio_copy_cycles, "actor": "CPU"},
            ],
        },
        {
            "mode": "interrupt_io",
            "label": "Interrupt-Driven I/O",
            "total_transfer_cycles": irq_total_cycles,
            "cpu_busy_cycles": irq_cpu_busy,
            "cpu_stall_cycles": 0,
            "cpu_free_cycles": irq_device_wait,
            "cpu_overhead_pct": round((irq_cpu_busy / irq_total_cycles) * 100, 2),
            "interrupt_count": num_irq_chunks,
            "cpu_cycles_saved_vs_pio": pio_cpu_busy - irq_cpu_busy,
            "throughput_mbps": _throughput_mbps(config.transfer_size_bytes, irq_total_cycles, config.cpu_clock_ghz),
            "timeline": [
                {"phase": "I/O Command", "cycles": irq_setup, "actor": "CPU"},
                {"phase": "Device Prep (CPU Free)", "cycles": irq_device_wait, "actor": "CPU_FREE"},
                {"phase": f"{num_irq_chunks}x ISR + Copy", "cycles": irq_isr_cycles, "actor": "ISR"},
            ],
        },
        {
            "mode": "dma_burst",
            "label": "DMA (Burst Mode)",
            "total_transfer_cycles": dma_burst_total_cycles,
            "cpu_busy_cycles": dma_burst_cpu_busy,
            "cpu_stall_cycles": dma_burst_bus_hold,
            "cpu_free_cycles": config.device_latency_cycles,
            "cpu_overhead_pct": round(
                ((dma_burst_cpu_busy + dma_burst_bus_hold) / dma_burst_total_cycles) * 100, 2
            ),
            "interrupt_count": 1,
            "cpu_cycles_saved_vs_pio": pio_cpu_busy - (dma_burst_cpu_busy + dma_burst_bus_hold),
            "throughput_mbps": _throughput_mbps(config.transfer_size_bytes, dma_burst_total_cycles, config.cpu_clock_ghz),
            "timeline": [
                {"phase": "DMA Descriptor Setup", "cycles": config.dma_setup_cycles, "actor": "CPU"},
                {"phase": "Storage Ready (CPU Free)", "cycles": config.device_latency_cycles, "actor": "CPU_FREE"},
                {"phase": "DMA Bus Burst", "cycles": dma_burst_bus_hold, "actor": "DMA_BURST"},
                {"phase": "Completion IRQ", "cycles": config.dma_completion_irq_cycles, "actor": "ISR"},
            ],
        },
        {
            "mode": "dma_cycle_stealing",
            "label": "DMA (Cycle-Stealing)",
            "total_transfer_cycles": dma_cs_total_cycles,
            "cpu_busy_cycles": dma_cs_cpu_busy,
            "cpu_stall_cycles": dma_cs_cpu_stalled,
            "cpu_free_cycles": config.device_latency_cycles + dma_cs_steal_cycles,
            "cpu_overhead_pct": round(
                ((dma_cs_cpu_busy + dma_cs_cpu_stalled) / dma_cs_total_cycles) * 100, 2
            ),
            "interrupt_count": 1,
            "cpu_cycles_saved_vs_pio": pio_cpu_busy - (dma_cs_cpu_busy + dma_cs_cpu_stalled),
            "throughput_mbps": _throughput_mbps(config.transfer_size_bytes, dma_cs_total_cycles, config.cpu_clock_ghz),
            "timeline": [
                {"phase": "DMA Descriptor Setup", "cycles": config.dma_setup_cycles, "actor": "CPU"},
                {"phase": "Storage Ready (CPU Free)", "cycles": config.device_latency_cycles, "actor": "CPU_FREE"},
                {"phase": "Interleaved CPU + Steal", "cycles": dma_cs_steal_cycles * 2, "actor": "DMA_STEAL"},
                {"phase": "Completion IRQ", "cycles": config.dma_completion_irq_cycles, "actor": "ISR"},
            ],
        },
    ]

    best_dma = min(modes[2:], key=lambda m: m["cpu_busy_cycles"] + m["cpu_stall_cycles"])

    return {
        "config": asdict(config),
        "num_words": num_words,
        "num_irq_chunks": num_irq_chunks,
        "modes": modes,
        "summary": {
            "pio_cpu_cycles": pio_cpu_busy,
            "irq_cpu_cycles": irq_cpu_busy,
            "dma_burst_cpu_impact_cycles": dma_burst_cpu_busy + dma_burst_bus_hold,
            "dma_cycle_steal_cpu_impact_cycles": dma_cs_cpu_busy + dma_cs_cpu_stalled,
            "max_cpu_cycles_saved_by_dma": pio_cpu_busy - (best_dma["cpu_busy_cycles"] + best_dma["cpu_stall_cycles"]),
            "speedup_vs_pio": round(pio_cpu_busy / max(1, best_dma["cpu_busy_cycles"] + best_dma["cpu_stall_cycles"]), 2),
        },
    }
