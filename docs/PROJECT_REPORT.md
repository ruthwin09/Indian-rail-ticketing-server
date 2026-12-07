# Project Report: Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers

**Course:** Computer Organization and Architecture (`UE25CS2302`)  
**Semester:** 3rd Semester · 2nd Year B.Tech (SCST · FET)  
**Institution:** GM University, Davanagere — 577 006, Karnataka  
**Faculty Guide:** Dr. Neelambike S  

---

## 1. Cover Page
- **PBL Title:** Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers  
- **Academic Term:** August – November 2026 (14 Weeks)  
- **Repository:** `https://github.com/ruthwin09/Indian-rail-ticketing-server.git`

## 2. Abstract
High-concurrency online railway reservation portals such as India's Tatkal booking window experience extreme bursts of concurrent memory accesses over shared train-quota headers, sequential coach seat-maps, repeated PNR enquiries, and transactional booking commits. This project presents an integrated Computer Organization and Architecture (COA) simulation testbed that models the complete memory and I/O subsystem of an Indian Rail ticketing server: a multi-level set-associative L1/L2 cache hierarchy, virtual memory paging with TLB and FIFO/LRU replacement, bit-level IEEE 754 single-precision floating-point fee arithmetic, Programmed/Interrupt/DMA storage interfacing, and multi-core cache coherence contention. Supported by CircuitVerse hardware schematics, CPUlator ARMv7 assembly kernels, a Tinkercad Arduino monitor, and an interactive glassmorphism web workbench, the simulator quantitatively evaluates hit ratios, AMAT, CPI, page-fault rates, rounding drift, and CPU cycles saved by DMA.

## 3. Introduction
Modern ticketing servers process tens of thousands of requests per second. While CPU clock speeds scale rapidly, DRAM and secondary storage latencies create a severe "Memory Wall." Evaluating how cache geometry (size, block size, associativity, replacement, write policy), virtual-to-physical translation (TLB and paging), floating-point precision in fare calculation, and I/O DMA offloading interact under realistic Tatkal workloads is essential for systems architects.

## 4. Problem Statement
Design and develop a simulation testbed modeling the complete memory subsystem of an Indian Rail ticketing server and evaluate its performance under simulated normal and peak Tatkal booking loads, encompassing multi-level set-associative caching, virtual memory paging with TLB, IEEE 754 floating-point fare/tax/refund processing, DMA vs PIO/Interrupt I/O interfacing, multi-core concurrency, exception handling, and hardware/assembly demonstrations.

## 5. Project Objectives
1. Apply memory hierarchy principles (L1/L2 cache, DRAM, secondary storage) to an Indian Rail workload.
2. Implement and compare Direct-Mapped, N-Way Set-Associative, and Fully-Associative mapping with LRU/FIFO/Random replacement and Write-Through/Write-Back policies.
3. Model Virtual Memory address translation, TLB lookup, page-fault handling, and FIFO/LRU page replacement.
4. Implement bit-level IEEE 754 single-precision arithmetic for fare, GST, Tatkal surcharge, and refund processing with rounding-error comparison and overflow/underflow traps.
5. Model and compare Programmed I/O, Interrupt-Driven I/O, and DMA (Burst & Cycle-Stealing).
6. Quantify multi-core parallel cache contention, MESI invalidations, CPI, and throughput.
7. Deliver supporting CircuitVerse logic circuits, CPUlator ARMv7 assembly programs, and an interactive GUI + CLI.

## 6. Methodology & Design
- **Workload Model (`simulator/workload.py`)**: Synthesizes deterministic traces across four memory segments (`hot_train`, `seat_map`, `pnr_enquiry`, `booking_tx`) with Zipfian train skew and configurable locality/write ratio.
- **Cache Hierarchy (`simulator/cache.py`)**: Models L1 + L2 + DRAM with Hill & Smith 3Cs miss attribution (via shadow fully-associative LRU tracker) and computes both theoretical formula AMAT and cycle-accurate effective AMAT.
- **Virtual Memory (`simulator/virtual_memory.py`)**: Decomposes Virtual Address into VPN + Offset, probes configurable TLB, walks Page Table on TLB miss, and resolves page faults via FIFO/LRU frame eviction with TLB shootdown.
- **IEEE 754 FP32 ALU (`simulator/ieee754.py`)**: Performs integer significand alignment with Guard/Round/Sticky bits across 4 rounding modes and evaluates financial rounding drift against exact `Decimal`.
- **I/O & DMA (`simulator/io_dma.py`)**: Models busy-wait polling (PIO), per-chunk ISR switching (Interrupt I/O), and DMA Burst / Cycle-Stealing bus timing.
- **Multi-Core (`simulator/parallel.py`)**: Models private L1 caches per core, shared L2 port contention, and MESI write-invalidate coherence misses on shared seat-map writes.

## 7. Implementation
- **Backend & Simulator:** Python 3.14, FastAPI, Uvicorn, Pydantic (`simulator/`, `api/server.py`, `cli.py`, `main.py`).
- **Frontend UI:** Interactive Glassmorphism Single-Page Application (`frontend/`) styled with Mocha Brown (`#6F4E37`), Platinum Silver (`#E5E4E2`), and Pale Lavender (`#E6E0F0`), featuring live SVG pipeline diagrams, design-sweep dual-axis charts, 32-bit IEEE 754 register bit-cells, DMA bus timelines, and a live CircuitVerse gate simulator.
- **Hardware & Assembly:** CircuitVerse `.cv` schematics (`tag_comparator.cv`, `fp_adder.cv`, `dma_controller.cv`), CPUlator ARMv7 `.s` kernels (`cache_tag_lookup.s`, `ieee754_rail_fare.s`, `dma_vs_pio_transfer.s`), and Tinkercad `.ino` monitor (`irctc_io_monitor.ino`).

## 8. Results & Discussion
Representative observations from the simulator (2,000 Peak Tatkal requests, 4 cores, 64B blocks):
- Increasing L1 associativity from Direct-Mapped (1-way) to 4-Way Set-Associative eliminates conflict misses on hot train headers and improves L1 hit ratio while reducing AMAT.
- Write-Back caching cuts Main Memory write traffic significantly compared to Write-Through during write-heavy Tatkal seat locking (`~38%` writes).
- DMA Burst and Cycle-Stealing reduce CPU busy cycles by **~88–99%** compared to Programmed I/O polling for 4 KB seat-map/PNR page flushes.
- Multi-core scaling increases aggregate booking throughput while introducing measurable MESI coherence invalidations on shared hot train blocks.
- IEEE 754 single-precision rounding modes introduce sub-paise single-ticket variance that accumulates into measurable INR drift across 100,000+ Tatkal transactions.

## 9. Conclusion & Future Scope
The testbed successfully demonstrates how cache geometry, TLB/page-table sizing, floating-point representation, DMA offloading, and multi-core coherence jointly govern the latency and CPI of an Indian Rail ticketing server. Future extensions include non-blocking MSHR caches, NUMA multi-socket memory controllers, and live trace replay from production server logs.

## 10. References
1. Hennessy, J. L., & Patterson, D. A., *Computer Architecture: A Quantitative Approach*, Morgan Kaufmann.
2. Patterson, D. A., & Hennessy, J. L., *Computer Organization and Design (ARM Edition)*.
3. IEEE Standard for Floating-Point Arithmetic (IEEE Std 754-2019).
4. CircuitVerse Digital Logic Simulator (`https://circuitverse.org`) & CPUlator (`https://cpulator.01xz.net`).

---

## Individual Contribution Declaration

| Name | Role | Contribution | % Contribution | Signature |
| :--- | :--- | :--- | :--- | :--- |
| Member 1 | Cache & VM Architect | L1/L2 cache hierarchy, 3Cs, AMAT, TLB & Paging | 25% | |
| Member 2 | Arithmetic & I/O Lead | Bit-level IEEE 754 FP32 ALU, Fee processor, DMA/PIO models | 25% | |
| Member 3 | Workload & Parallel Lead | Tatkal trace generator, multi-core MESI coherence, Pytest suite | 25% | |
| Member 4 | UI & Hardware Integration | Glassmorphism Web UI, CircuitVerse, CPUlator ARMv7, Tinkercad | 25% | |
