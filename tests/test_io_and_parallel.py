from simulator.engine import FullSimulationRequest, run_design_sweep, run_integrated_simulation
from simulator.io_dma import IOConfig, simulate_io_comparison
from simulator.parallel import ParallelConfig, run_parallel_simulation
from simulator.workload import WorkloadConfig, generate_workload


def test_dma_saves_cpu_cycles_over_pio_and_irq():
    res = simulate_io_comparison(IOConfig(transfer_size_bytes=4096))
    modes = {m["mode"]: m for m in res["modes"]}
    assert modes["dma_burst"]["cpu_busy_cycles"] < modes["interrupt_io"]["cpu_busy_cycles"]
    assert modes["interrupt_io"]["cpu_busy_cycles"] < modes["programmed_io"]["cpu_busy_cycles"]
    assert res["summary"]["max_cpu_cycles_saved_by_dma"] > 0


def test_parallel_cores_coherence_and_integrated_engine():
    wl = generate_workload(WorkloadConfig(mode="peak_tatkal", num_requests=600, num_cores=4, seed=7))
    p_res = run_parallel_simulation(wl["requests"], ParallelConfig(num_cores=4))
    assert p_res["num_cores"] == 4
    assert p_res["coherence_invalidations"] > 0
    assert p_res["effective_speedup"] > 1.0

    full = run_integrated_simulation(FullSimulationRequest(num_requests=400, num_cores=4))
    assert full["kpis"]["total_execution_cycles"] > 0
    assert 0.0 <= full["kpis"]["l1_hit_ratio"] <= 1.0

    sweep = run_design_sweep(FullSimulationRequest(num_requests=400), sweep_axis="associativity")
    assert len(sweep["points"]) >= 3
