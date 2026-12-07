"""Interactive Menu- and Command-Driven CLI for the Indian Rail COA Simulator."""

from __future__ import annotations

import argparse
import json

from simulator.engine import (
    FullSimulationRequest,
    run_design_sweep,
    run_integrated_simulation,
)
from simulator.exceptions import SimulatorError
from simulator.ieee754 import calculate_rail_fare_ieee754
from simulator.io_dma import IOConfig, simulate_io_comparison


def _print_banner() -> None:
    print("=" * 74)
    print("  Indian Rail Ticketing Server - COA Memory Subsystem Simulator (CLI)")
    print("  Course: UE25CS2302 | Cache, VM/TLB, IEEE 754, DMA & Parallel Cores")
    print("=" * 74)


def _print_sim_summary(res: dict) -> None:
    k = res["kpis"]
    c = res["cache"]
    vm = res["virtual_memory"]
    io_s = res["io_dma"]["summary"]
    print("\n--- Simulation KPIs ---")
    print(f"  L1 Hit Ratio          : {k['l1_hit_ratio']*100:.2f}%  (3Cs: Comp={c['l1']['compulsory_misses']}, Cap={c['l1']['capacity_misses']}, Conf={c['l1']['conflict_misses']})")
    if k["l2_hit_ratio"] is not None:
        print(f"  L2 Hit Ratio          : {k['l2_hit_ratio']*100:.2f}%")
    print(f"  Theoretical AMAT      : {k['theoretical_amat_cycles']:.4f} cycles")
    print(f"  Effective AMAT        : {k['effective_amat_cycles']:.4f} cycles")
    print(f"  TLB Hit Rate          : {k['tlb_hit_rate']*100:.2f}% | Page Faults: {vm['page_faults']} ({k['page_fault_rate']*100:.2f}%)")
    print(f"  Total Exec Cycles     : {k['total_execution_cycles']:,} | CPI: {k['cpi']:.4f}")
    print(f"  Parallel Speedup      : {k['parallel_speedup']}x | Coherence Misses: {k['coherence_misses']}")
    print(f"  CPU Cycles Saved (DMA): {io_s['max_cpu_cycles_saved_by_dma']:,} ({io_s['speedup_vs_pio']}x vs PIO)")


def interactive_menu() -> None:
    _print_banner()
    cfg = FullSimulationRequest()

    while True:
        print("\n[Menu]")
        print(f"  1. Run Integrated Simulation (mode={cfg.workload_mode}, L1={cfg.l1_size_bytes}B/{cfg.l1_associativity}-way/{cfg.l1_replacement}, cores={cfg.num_cores})")
        print("  2. Configure Simulation Parameters")
        print("  3. Run Associativity / Cache Size Design Sweep")
        print("  4. IEEE 754 Rail Fare, GST, Tatkal & Refund Calculator")
        print("  5. I/O Interfacing & DMA Comparison (PIO vs IRQ vs DMA)")
        print("  0. Exit")

        choice = input("\nSelect option: ").strip()
        try:
            if choice == "1":
                res = run_integrated_simulation(cfg)
                _print_sim_summary(res)
            elif choice == "2":
                mode = input(f"Workload mode [normal/peak_tatkal] ({cfg.workload_mode}): ").strip()
                if mode:
                    cfg.workload_mode = mode  # type: ignore[assignment]
                reqs = input(f"Number of requests ({cfg.num_requests}): ").strip()
                if reqs:
                    cfg.num_requests = int(reqs)
                l1_sz = input(f"L1 size bytes ({cfg.l1_size_bytes}): ").strip()
                if l1_sz:
                    cfg.l1_size_bytes = int(l1_sz)
                l1_assoc = input(f"L1 associativity ({cfg.l1_associativity}): ").strip()
                if l1_assoc:
                    cfg.l1_associativity = int(l1_assoc)
                pol = input(f"L1 replacement [LRU/FIFO/Random] ({cfg.l1_replacement}): ").strip()
                if pol:
                    cfg.l1_replacement = pol  # type: ignore[assignment]
                wpol = input(f"L1 write policy [write-back/write-through] ({cfg.l1_write_policy}): ").strip()
                if wpol:
                    cfg.l1_write_policy = wpol  # type: ignore[assignment]
                cores = input(f"Parallel cores [1-16] ({cfg.num_cores}): ").strip()
                if cores:
                    cfg.num_cores = int(cores)
                print("Configuration updated.")
            elif choice == "3":
                axis = input("Sweep axis [associativity/l1_size/block_size/replacement_policy/num_cores] (associativity): ").strip() or "associativity"
                sw = run_design_sweep(cfg, sweep_axis=axis)
                print(f"\n--- Sweep: {sw['sweep_axis']} ---")
                for pt in sw["points"]:
                    print(" ", pt)
            elif choice == "4":
                fare = float(input("Base fare INR (1450.75): ").strip() or "1450.75")
                cls = input("Train class [SL/3A/2A/1A/CC/EC] (3A): ").strip() or "3A"
                tatkal = (input("Tatkal booking? [y/n] (y): ").strip() or "y").lower() == "y"
                out = calculate_rail_fare_ieee754(base_fare=fare, train_class=cls, is_tatkal=tatkal)
                p = out["primary"]
                print(f"\nFP32 Total: INR {p['components']['total_fare_fp32']['value_str']} ({p['components']['total_fare_fp32']['hex_str']})")
                print(f"Exact Dec : INR {p['exact_decimal']['total_fare']}")
                print(f"Abs Error : INR {p['rounding_error']['total_abs_error_inr']:.8f}")
            elif choice == "5":
                sz = int(input("Transfer size bytes (4096): ").strip() or "4096")
                io_res = simulate_io_comparison(IOConfig(transfer_size_bytes=sz))
                print("\n--- I/O Comparison ---")
                for m in io_res["modes"]:
                    print(f"  {m['label']:24s} | Total={m['total_transfer_cycles']:6d} cyc | CPU Busy={m['cpu_busy_cycles']:6d} cyc | Saved={m['cpu_cycles_saved_vs_pio']:6d}")
            elif choice == "0":
                print("Goodbye.")
                break
            else:
                print("Invalid option.")
        except (SimulatorError, ValueError) as exc:
            print(f"[ERROR] {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Indian Rail COA Memory Subsystem Simulator CLI")
    parser.add_argument("--mode", choices=["normal", "peak_tatkal"], default="peak_tatkal")
    parser.add_argument("--requests", type=int, default=2000)
    parser.add_argument("--l1-size", type=int, default=2048)
    parser.add_argument("--l1-assoc", type=int, default=4)
    parser.add_argument("--cores", type=int, default=4)
    parser.add_argument("--json", action="store_true", help="Run batch simulation and emit JSON")
    args = parser.parse_args()

    if args.json:
        res = run_integrated_simulation(
            FullSimulationRequest(
                workload_mode=args.mode,
                num_requests=args.requests,
                l1_size_bytes=args.l1_size,
                l1_associativity=args.l1_assoc,
                num_cores=args.cores,
            )
        )
        print(json.dumps(res["kpis"], indent=2))
    else:
        interactive_menu()


if __name__ == "__main__":
    main()
