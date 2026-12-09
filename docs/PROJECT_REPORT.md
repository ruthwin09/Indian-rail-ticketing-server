# Srishyla Education Trust ®
# GM UNIVERSITY
*(Established under the Karnataka State Act No. 19 of 2023)*  
Post Box No. 4, P. B. Road, Davanagere – 577 006, Karnataka | India  
**FACULTY OF ENGINEERING AND TECHNOLOGY · SCHOOL OF COMPUTER SCIENCE AND ENGINEERING**  
**DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING**

---

- **Course:** Computer Organization and Architecture  
- **Course Code:** `UE25CS2302`  
- **PBL Title:** *Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers (with Production-Grade BharatRail Seat Booking & Payment Portal)*  
- **Objective:** To design and develop a simulation testbed modelling the complete memory and I/O subsystem of an Indian Rail ticketing server, integrate it with an interactive production-ready railway seat booking and payment platform (`BharatRail`), and evaluate its performance under simulated peak booking loads.

### Students Details

| Name of the Student | USN |
| :--- | :--- |
| [Student 1 Name] | [USN] |
| [Student 2 Name] | [USN] |
| [Student 3 Name] | [USN] |
| [Student 4 Name] | [USN] |

| Field | Details | Field | Details |
| :--- | :--- | :--- | :--- |
| **Semester & Section** | 3rd Semester · Section [ ] | **Academic Year** | 2026 – 2027 |
| **Faculty In-Charge** | Dr. Neelambike S | **Date of Submission** | 30 November 2026 |

**Learning Outcome:** Design, implement and evaluate a memory-hierarchy and I/O simulator covering cache, virtual memory, IEEE 754 arithmetic, DMA, and parallel processing, and validate the architecture against real interactive ticketing transactions using quantitative metrics.

### Evaluation Rubrics (Total: 20 Marks)

| CO’s | Assessment Parameter | Assignment Marks (Out of 40) | Obtained Marks (Out of 40) | Converted Marks (Out of 20) | Obtained Marks (Out of 20) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **CO2** | Documentation | 2 | | 1 | |
| **CO3** | Problem Understanding, Viva | 8 | | 4 | |
| **CO4** | Design & Report Quality | 6 | | 3 | |
| **CO5** | Implementation & Technical Contribution | 10 | | 5 | |
| **CO6** | Application Development, Integration, Innovation, Demonstration, & Teamwork | 14 | | 7 | |

**Student Signature:** ________________________ &nbsp;&nbsp;&nbsp;&nbsp; **Faculty Signature:** ________________________

---

## ABSTRACT

High-concurrency ticket booking engines, such as Indian Rail ticketing servers during 10:00 AM Tatkal openings, suffer severe latency bottlenecks when thousands of concurrent passengers query coach seat maps, check PNR status repeatedly, lock berths, and complete fare payments on the same hot trains. A major share of this latency originates in the memory and input/output subsystem rather than the CPU execution core alone.

This project delivers **BharatRail & the COA Memory Subsystem Simulation Testbed**, uniting two tightly coupled layers:
1. **A Quantitative COA Simulation Engine** modelling synthetic normal/peak Tatkal booking traces, a multi-level L1/L2 set-associative cache hierarchy with Hill & Smith 3Cs miss classification and AMAT calculation, a Virtual Memory Manager with associative TLB and FIFO/LRU page replacement, a bit-level IEEE 754 single-precision (`FP32`) ALU for fare/GST/Tatkal/refund computation with exact `Decimal` rounding-error comparison, Programmed/Interrupt/DMA (Burst and Cycle-Stealing) I/O controllers, and multi-core MESI write-invalidate cache contention.
2. **A Production-Ready Railway Ticketing & Payment Replica (`BharatRail`)** backed by SQLite WAL atomic transactions, providing live route search across 10 Indian Rail stations and 10 trains, interactive coach floorplan berth selection with 5-minute TTL seat locks, multi-mode payment processing (UPI/QR, Card, NetBanking, eWallet), printable Electronic Reservation Slips (ERS) with 10-digit PNRs, and instant cancellation refunds—where every real user action streams live hardware probes into the COA memory engine.

The software platform is reinforced by hardware-level digital logic schematics in **CircuitVerse** (tag comparator, FP32 adder, DMA controller), **CPUlator ARMv7** assembly programs, a **Tinkercad** Arduino Uno hardware monitor, an interactive **Glassmorphism Web UI** (Mocha Brown `#6F4E37`, Platinum Silver `#E5E4E2`, Pale Lavender `#E6E0F0`), and an automated **18-test Pytest suite**.

**Keywords:** cache memory, 3Cs misses, AMAT, virtual memory, TLB, IEEE 754 FP32, DMA, MESI coherence, Indian Rail ticketing, SQLite WAL.

---

## CONTENTS

1. [Introduction](#1-introduction)
2. [Problem Statement](#2-problem-statement)
3. [Project Objectives](#3-project-objectives)
4. [Methodology / Design](#4-methodology--design)
5. [Implementation](#5-implementation)
6. [Results & Discussion](#6-results--discussion)
7. [Project Demonstration (Live Platform Screenshots)](#7-project-demonstration-live-platform-screenshots)
8. [Conclusion & Future Scope](#8-conclusion--future-scope)
9. [References](#9-references)
10. [Individual Contribution Declaration](#10-individual-contribution-declaration)

---

## 1. Introduction

### 1.1 Background
Indian Railways operates one of the highest-volume reservation systems globally, serving millions of passengers daily across web and mobile portals. During fixed booking windows such as Tatkal (10:00 AM AC, 11:00 AM Sleeper), massive request spikes converge on a small subset of trains, coach seat-maps, PNR lookup records, and payment ledgers. Every user action—searching availability, loading a coach floorplan, locking a berth, computing taxes, or persisting a confirmed PNR—triggers memory hierarchies and storage I/O paths whose latency dictates end-to-end user responsiveness.

### 1.2 Memory Hierarchy in Ticketing Servers
No single storage technology is simultaneously ultra-fast, high-capacity, and inexpensive. Server processors bridge the CPU–DRAM "Memory Wall" using a hierarchy of L1/L2 caches, main memory (DRAM), and secondary storage (NVMe/SSD):
- **Cache Memory**: Exploits temporal locality (hot trains, repeated PNR enquiries) and spatial locality (contiguous coach/berth arrays) across Direct-Mapped, Set-Associative, and Fully-Associative organizations with LRU/FIFO/Random replacement and Write-Through/Write-Back policies.
- **Virtual Memory**: Translates virtual segment addresses via a Translation Lookaside Buffer (TLB) and Page Table, handling page faults with FIFO/LRU replacement.
- **Computer Arithmetic (IEEE 754)**: Computes base fares, 5% GST, Tatkal surcharges, and cancellation refunds in 32-bit single-precision floating point and measures rounding drift against exact decimal currency.
- **I/O Organization**: Contrasts CPU-bound Programmed I/O (PIO) polling against Interrupt-Driven I/O and Direct Memory Access (DMA Burst and Cycle-Stealing) for persisting PNR logs.
- **Parallel Processing**: Models multi-core booking workers sharing L2 cache and contending via MESI write-invalidate coherence on hot seat-map blocks.

### 1.3 Scope of the Project
The platform combines **both**:
1. A deterministic, cycle-accurate **COA Memory & I/O Simulation Testbed** (Web Workbench + CLI) for architectural parameter sweeps (`associativity`, `L1 size`, `block size`, `replacement policy`, `core count`).
2. A **live, production-ready Indian Rail Ticketing & Payment Replica (`BharatRail`)** backed by SQLite WAL persistence whose real bookings, seat holds, UPI/Card payments, PNR enquiries, and cancellations execute directly through the live COA Cache/TLB/IEEE 754/DMA telemetry engine.

---

## 2. Problem Statement

Design and develop a simulation testbed that models the complete memory subsystem of an Indian Rail ticketing server and evaluates its performance under simulated peak booking loads, integrated with a live interactive booking and payment portal. Specifically, the system must:
1. Model a multi-level, set-associative cache hierarchy (L1 + L2 + DRAM) and report hit ratio, miss ratio, 3Cs breakdown, and Average Memory Access Time (AMAT).
2. Model virtual memory paging with a Page Table, TLB, page-fault handling, and FIFO/LRU page replacement.
3. Process fares, taxes, Tatkal surcharges, and refunds using bit-level IEEE 754 single-precision arithmetic with rounding-error comparison.
4. Model I/O interfacing (Programmed I/O, Interrupt-Driven I/O, DMA Burst, and DMA Cycle-Stealing) for storage access.
5. Generate synthetic normal and peak-load Tatkal workloads and evaluate multi-core parallel contention, CPI, and execution cycles.
6. Provide both a menu/command-driven CLI and an interactive Glassmorphism Web UI featuring a complete train search, coach berth map, payment gateway, E-ticket (ERS), and PNR cancellation portal.

### Assumptions and Constraints
- Memory timings are expressed in clock cycles (default: L1 hit = `1`, L2 hit = `10`, Main Memory = `100`, TLB hit = `1`, Page Table walk = `20`, Page Fault swap = `5000`, CPU clock = `2.5 GHz`).
- Synthetic traces use a 21-bit (2 MB) default word-aligned virtual address space with a deterministic `seed` for exact reproducibility.
- Live ticketing transactions use SQLite WAL mode with `BEGIN IMMEDIATE` atomic locking and a 300-second seat-hold TTL to guarantee zero double-booking.

---

## 3. Project Objectives

1. Apply memory hierarchy principles (L1/L2 cache, DRAM, secondary storage) to realistic Indian Rail booking workloads.
2. Implement and compare Direct-Mapped, N-Way Set-Associative, and Fully-Associative mapping with LRU, FIFO, and Random replacement and Write-Through vs Write-Back policies.
3. Model virtual memory paging, address translation, TLB hit/miss behavior, and FIFO/LRU page replacement.
4. Implement bit-level IEEE 754 FP32 representation and arithmetic (`ADD`, `SUB`, `MUL`, `DIV`) across four rounding modes with overflow/underflow/div-zero/NaN exception traps.
5. Quantify CPU cycles saved by DMA (Burst & Cycle-Stealing) compared to Programmed I/O and Interrupt-Driven I/O.
6. Analyze multi-core parallel speedup, MESI coherence invalidations, and shared L2 contention.
7. Deliver an interactive Glassmorphism ticketing & simulator workbench backed by CircuitVerse circuits, CPUlator ARMv7 assembly kernels, and a Tinkercad Arduino monitor.

---

## 4. Methodology / Design

### 4.1 System Architecture

```mermaid
flowchart LR
    UI["Glassmorphism Web UI & CLI (BharatRail Portal + COA Workbench)"]
    API["FastAPI REST Server (api/server.py)"]
    TICKET["Ticketing & Payment Engine (ticketing/service.py + SQLite WAL)"]
    TELEM["Live COA Telemetry Hook (ticketing/telemetry.py)"]
    WL["Workload Generator (normal / peak_tatkal)"]
    VM["Virtual Memory (TLB + Page Table)"]
    L1["L1 Cache (Private / N-Way)"]
    L2["L2 Cache (Shared)"]
    RAM["Main Memory (DRAM)"]
    DMA["I/O & DMA Controller (PIO / IRQ / Burst / Steal)"]
    FP["IEEE 754 FP32 ALU (Fare / GST / Tatkal / Refund)"]

    UI --> API
    API --> TICKET
    API --> WL
    TICKET --> TELEM
    TICKET --> FP
    TELEM --> VM
    WL --> VM
    VM --> L1 --> L2 --> RAM --> DMA
```

**Table 1: Core Software & Ticketing Modules**

| Module | Source File | Key Responsibilities & Parameters |
| :--- | :--- | :--- |
| **Workload Generator** | `simulator/workload.py` | Normal & Peak Tatkal synthetic traces across `hot_train`, `seat_map`, `pnr_enquiry`, `booking_tx` (`locality`, `write_ratio`, `num_cores`, `seed`). |
| **Cache Hierarchy** | `simulator/cache.py` | Multi-level L1/L2 + DRAM (`size_bytes`, `block_size_bytes`, `associativity`, `LRU`/`FIFO`/`Random`, `write-back`/`write-through`, 3Cs & AMAT). |
| **Virtual Memory** | `simulator/virtual_memory.py` | Configurable VA/PA space, `page_size_bytes`, `tlb_entries`, `LRU`/`FIFO` page replacement, dirty swap tracking. |
| **IEEE 754 FP32 ALU** | `simulator/ieee754.py` | Sign/Exponent/Mantissa bit packing, Guard/Round/Sticky alignment, 4 rounding modes, IRCTC fare/GST/Tatkal/refund & `Decimal` drift. |
| **I/O & DMA Controller** | `simulator/io_dma.py` | PIO polling, Interrupt I/O, DMA Burst, DMA Cycle-Stealing (`transfer_size_bytes`, `device_latency_cycles`, `isr_overhead_cycles`). |
| **Parallel Core Engine** | `simulator/parallel.py` | 1–16 cores with private L1s, shared L2 contention delay, MESI write-invalidate tracking, per-core CPI & throughput. |
| **Integrated Engine** | `simulator/engine.py` | End-to-end simulation pipeline, design sweeps (`associativity`, `l1_size`, `block_size`, `replacement_policy`, `num_cores`), gate-level tag comparator. |
| **Ticketing & Payment** | `ticketing/database.py`, `ticketing/service.py` | SQLite WAL catalog, atomic berth holds, UPI/Card/NetBanking/eWallet validation, 10-digit PNR ERS, cancellation refunds. |

### 4.2 Workload Model
Addresses map into four distinct virtual memory segments (`hot_train`: `0x010000`, `seat_map`: `0x040000`, `pnr_enquiry`: `0x0C0000`, `booking_tx`: `0x120000`). In `peak_tatkal` mode, 30% of accesses target Zipf-skewed hot trains (`12951`, `12002`, `22436`, `12260`, `12622`), 35% scan sequential coach arrays, 15% probe hot PNR blocks, and 20% execute write-heavy booking commits (`~38%` overall writes vs `~16%` in `normal` mode).

### 4.3 Cache Design, 3Cs Classification & AMAT
For cache capacity $C$, block size $B$, and associativity $A$:

$$\text{Blocks} = \frac{C}{B}, \qquad \text{Sets} = \frac{C}{B \cdot A}, \qquad \text{OffsetBits} = \log_2(B), \qquad \text{IndexBits} = \log_2(\text{Sets})$$

`CacheLevel` maintains a parallel fully-associative LRU shadow cache of identical block capacity to classify every miss using the textbook Hill & Smith 3Cs taxonomy: **Compulsory** (first access to block), **Capacity** (misses even in fully-associative shadow), and **Conflict** (hits in shadow, misses due to set mapping).

Multi-level Average Memory Access Time (AMAT) is computed as:

$$\text{AMAT} = t_{\text{L1}} + m_{\text{L1}} \cdot \left( t_{\text{L2}} + m_{\text{L2}} \cdot t_{\text{DRAM}} \right)$$

alongside **Effective Simulated AMAT** (`total_memory_cycles / total_accesses`), capturing write-through and dirty write-back traffic.

### 4.4 Virtual Memory & Address Translation Flow

```mermaid
flowchart LR
    VA["Virtual Address (VPN | Offset)"] --> TLB{"TLB Lookup"}
    TLB -->|Hit 1 cyc| PA["Physical Address (PFN | Offset)"]
    TLB -->|Miss +20 cyc| PT{"Page Table Walk"}
    PT -->|Resident| UPD["Update TLB"] --> PA
    PT -->|Page Fault +5000 cyc| EV["FIFO/LRU Frame Replacement"] --> UPD
    PA --> L1["L1 / L2 Cache Hierarchy"]
```

### 4.5 Floating-Point Fee Processing (IEEE 754 Single Precision)
Each 32-bit value encodes `Sign (1b) | Biased Exponent (8b, bias 127) | Mantissa (23b)`. `simulator/ieee754.py` performs explicit integer significand alignment with **Guard, Round, and Sticky bits** across four rounding modes (`round_nearest_even`, `round_toward_zero`, `round_toward_pos_inf`, `round_toward_neg_inf`) and compares every component (Base Fare, Tatkal Surcharge, 5% AC GST, Convenience Fee, and Cancellation Refund) against Python `Decimal` ground truth.

### 4.6 I/O Interfacing & Parallel Processing

**Table 2: I/O Transfer Strategies Compared (`simulator/io_dma.py`)**

| Technique | Transfer Mechanism | CPU Involvement |
| :--- | :--- | :--- |
| **Programmed I/O (PIO)** | CPU polls device status register and copies each word | 100% CPU blocked for entire transfer |
| **Interrupt-Driven I/O** | Device raises IRQ every chunk (`128 B`); CPU runs ISR | CPU free during device latency; pays per-chunk ISR cost |
| **DMA (Burst Mode)** | DMA holds bus for contiguous block + 1 completion IRQ | Minimal CPU setup (`24 cyc`) + 1 ISR (`30 cyc`) |
| **DMA (Cycle-Stealing)** | DMA steals 1 bus cycle/word interleaved with CPU | CPU executes concurrently with minimal bus stall |

For parallel processing (`simulator/parallel.py`), $N$ cores each maintain a private L1 cache while sharing L2 and DRAM. Writes to shared train/seat-map blocks invalidate peer L1 lines (MESI write-invalidate) and incur shared L2 port contention penalties.

---

## 5. Implementation

### 5.1 Tools and Environment

**Table 3: Implementation Stack**

| Component | Technology / Details |
| :--- | :--- |
| **Backend & Simulator** | Python 3.14, FastAPI, Uvicorn, Pydantic (`simulator/`, `ticketing/`, `api/server.py`) |
| **Database Persistence** | SQLite 3 (WAL mode, `BEGIN IMMEDIATE` atomic berth locking) |
| **Frontend UI** | Glassmorphism SPA (HTML5, CSS3, ES6 Modules, interactive SVG charts) |
| **Testing** | Pytest 9.2 + FastAPI `TestClient` (18 unit & E2E tests) |
| **Hardware & Assembly** | CircuitVerse (`.cv`), CPUlator ARMv7 (`.s`), Tinkercad Arduino Uno (`.ino`) |
| **CLI Interface** | `cli.py` (interactive menu-driven + `--json` batch mode) |

### 5.2 Key Code Excerpts

#### Cache Set Probe & 3Cs Attribution (`simulator/cache.py`)
```python
for way_idx, line in enumerate(cache_set):
    if line.valid and line.tag == tag:
        line.last_used_tick = self.tick
        self.stats.hits += 1
        self._touch_shadow(block_addr)
        if op == "W" and self.config.write_policy == "write-back":
            line.dirty = True
        return {"hit": True, "way": way_idx, **decoded}

self.stats.misses += 1
miss_type = self._classify_miss(block_addr)  # compulsory / capacity / conflict
```

#### Bit-Level IEEE 754 Normalization & Rounding (`simulator/ieee754.py`)
```python
if _should_round_up(sign, main & 1, guard, sticky, mode):
    main += 1
    if not is_subnormal_target and main >= (1 << (MANTISSA_BITS + 1)):
        main >>= 1
        exp += 1
if exp > 127:
    flags.overflow = True
    if trap_exceptions:
        raise FloatingPointOverflowError("IEEE 754 FP32 overflow")
```

#### Atomic Seat Hold in SQLite WAL (`ticketing/service.py`)
```python
conn.execute("BEGIN IMMEDIATE")
_purge_expired_holds(conn)
if row["status"] != "AVAILABLE":
    raise TicketingError(f"Seat {coach}-{berth_no} is currently {row['status']}.",
                         code="SEAT_UNAVAILABLE", status_code=409)
conn.execute("UPDATE seat_inventory SET status = 'HELD', hold_token = ?, hold_expires_at = ? WHERE id = ?",
             (hold_token, expires_at, row["id"]))
conn.execute("COMMIT")
```

### 5.3 Hardware-Level Demonstrations (`hardware/`)
- **CircuitVerse (`hardware/circuitverse/`)**:
  - `tag_comparator.cv`: 4-bit `XNOR` tag comparator + `Valid` `AND` gate + multi-way `OR` hit output.
  - `fp_adder.cv`: Exponent subtraction, alignment shift control, and mantissa adder blocks.
  - `dma_controller.cv`: `BUS_REQ`, `BUS_GRANT`, `BCR_ZERO`, and `IRQ_DONE` bus arbitration FSM.
- **CPUlator ARMv7 Assembly (`hardware/cpulator/`)**:
  - `cache_tag_lookup.s`: Extracts Offset `[5:0]`, Set Index `[9:6]`, and Tag `[31:10]`, tallying Hits (`R8`) & Misses (`R9`).
  - `ieee754_rail_fare.s`: Uses ARM VFP (`VMUL.F32`, `VADD.F32`, `VCMP.F32`) to compute IRCTC fare + Tatkal cap + 5% GST and extracts Sign (`R1`), Exponent (`R2`), and Mantissa (`R3`).
  - `dma_vs_pio_transfer.s`: Contrasts PIO polling loop cycles (`R6`) against DMA MMIO descriptor programming (`SAR`, `DAR`, `BCR`, `CTRL`, `R7`), storing cycles saved in `R8`.
- **Tinkercad Interfacing (`hardware/tinkercad/irctc_io_monitor.ino`)**: Arduino Uno sketch with Green/Red/Blue Hit/Miss/DMA LEDs, `INT0` pushbutton triggering Tatkal surge, and a 16×2 LCD telemetry display.

### 5.4 Exception Handling

**Table 4: Verified Exception Handling Matrix**

| Condition | Trigger Example | System Action |
| :--- | :--- | :--- |
| **Invalid Cache / VM Config** | `l1_size_bytes=3000` (non-power-of-2) or `block_size > size` | Raises `InvalidConfigurationError` → HTTP `400` + UI banner |
| **Invalid Memory Address** | Out-of-bounds VA (`0x20000` in 16-bit space) or negative address | Raises `InvalidAddressError` → HTTP `400` + error details |
| **FP32 Overflow / Underflow** | `3.4e38 * 10` or `1e-38 / 1e6` with trapping enabled | Raises `FloatingPointOverflowError` / `UnderflowError` → HTTP `400` |
| **FP32 Div-by-Zero / NaN** | `1450.75 / 0` or `0 / 0` | Raises `FloatingPointDivisionByZeroError` / `InvalidOperationError` |
| **Concurrent Seat Conflict** | Two users locking same berth simultaneously | Raises `TicketingError("SEAT_UNAVAILABLE")` → HTTP `409 Conflict` |
| **Payment Validation / Timeout** | Malformed UPI ID or simulated bank timeout | HTTP `400` / `402`; preserves active berth lock for retry |

---

## 6. Results & Discussion

### 6.1 Experimental Setup

**Table 5: Default Simulation Baseline (`seed = 42`)**

| Parameter | Baseline Value |
| :--- | :--- |
| **Workload** | `peak_tatkal`, `3,000` memory requests, locality `0.80`, `4` cores |
| **L1 Cache** | `2 KB` (`2048 B`), `64 B` blocks, `4-way` set-associative, `LRU`, `write-back`, `1 cyc` hit |
| **L2 Cache (Shared)** | `16 KB` (`16384 B`), `64 B` blocks, `8-way` set-associative, `LRU`, `write-back`, `10 cyc` hit |
| **Main Memory** | `100 cyc` latency |
| **Virtual Memory** | `4 KB` pages, `64` physical frames (`256 KB` RAM), `16-entry` fully-associative TLB (`LRU`) |

**Baseline Integrated KPIs**: L1 Hit Ratio = **`21.10%`** (`633/3000`), L2 Hit Ratio = **`62.35%`**, Global Hit Ratio = **`70.29%`**, Theoretical AMAT = **`38.60 cycles`**, Effective AMAT = **`67.86 cycles`**, TLB Hit Rate = **`85.07%`** (`2552/3000`), Page Faults = **`50`** (`1.67%`), Total Execution Cycles = **`484,684`**, CPI = **`161.56`**, DMA Cycles Saved = **`8,662`** (`9.04x` vs PIO).

### 6.2 Cache Sweeps & 3Cs Analysis

**Table 6: Measured L1 Associativity, Size, Block Size & Policy Sweeps (`3,000` Peak Tatkal Requests)**

| Sweep Dimension | Configuration | L1 Hit Ratio | AMAT (cycles) | Conflict Misses | Capacity Misses |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Associativity** (`2 KB`, `64 B`) | Direct-Mapped (1-Way) | `18.27%` | `39.05` | `313` | `1,358` |
| | 2-Way Set-Associative | `19.93%` | `38.82` | `224` | `1,397` |
| | 4-Way Set-Associative | `21.10%` | `38.60` | `163` | `1,423` |
| | 8-Way Set-Associative | `23.50%` | `38.44` | `76` | `1,438` |
| | Fully-Associative (32-Way) | `24.07%` | `38.44` | `0` | `1,497` |
| **L1 Cache Size** (`4-Way`) | `512 B` → `2 KB` → `4 KB` → `16 KB` | `7.07%` → `21.10%` → `31.53%` → `52.83%` | `32.49` → `31.50` → `31.33` → `33.83` | `49` → `163` → `230` → `334` | `1,958` → `1,423` → `1,043` → `300` |
| **Block Size** (`2 KB`, L1 only) | `16 B` / `32 B` / `64 B` / `128 B` | `20.43%` / `22.87%` / `21.10%` / `18.97%` | `80.57` / `78.13` / `79.90` / `82.03` | `95` / `150` / `163` / `138` | *(Compulsory: 1380→551)* |
| **Replacement** (`2 KB`, L1 only) | `LRU` / `FIFO` / `Random` | `21.10%` / `20.67%` / `19.77%` | `79.90` / `80.33` / `81.23` | — | *(Evictions: 2335 / 2348 / 2375)* |

### 6.3 IEEE 754 Single-Precision Fee & Rounding Error Results

Illustrative booking: **2 Passengers, AC 3 Tier (`3A`), Base Fare `₹1,450.75`, Tatkal (`₹400` cap/pax = `₹800`), 5% GST (`₹185.075`), Convenience Fee (`₹35.40`)**.

**Table 7: IEEE 754 FP32 Representation & Rounding Mode Drift (`round_nearest_even` vs `round_toward_pos_inf`)**

| Component / Mode | IEEE 754 FP32 Hex | FP32 Value (INR) | Exact Decimal (INR) | Abs Error (INR) | 100K-Tx Drift (INR) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Base Fare (2 pax)** | `0x45355800` | `2901.5` | `2901.500` | `0.00` | `₹0.00` |
| **Tatkal Surcharge** | `0x44480000` | `800.0` | `800.000` | `0.00` | `₹0.00` |
| **GST @ 5%** | `0x43391333` | `185.074997` | `185.075` | `3.05e-6` | `₹0.31` |
| **Total (`Round Nearest Even`)** | `0x45751F99` | `3921.974854` | `3921.975` | `1.46e-4` | **`₹14.65`** |
| **Total (`Toward Zero`)** | `0x45751F99` | `3921.974854` | `3921.975` | `1.46e-4` | **`₹14.65`** |
| **Total (`Toward +Inf`)** | `0x45751F9B` | `3921.975342` | `3921.975` | `3.42e-4` | **`₹34.18`** |
| **Total (`Toward -Inf`)** | `0x45751F99` | `3921.974854` | `3921.975` | `1.46e-4` | **`₹14.65`** |

### 6.4 I/O Interfacing & Multi-Core Scaling Results

**Table 8: 4 KB (`1,024` Words) Storage Transfer Comparison (`2.5 GHz` Clock, `240 cyc` Device Prep, `45 cyc` ISR)**

| I/O Mode | Total Cycles | CPU Busy Cycles | CPU Stall Cycles | Interrupts | CPU Cycles Saved vs PIO | Throughput |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Programmed I/O (PIO)** | `9,740` | `9,740` | `0` | `0` | `0` | `1,002.63 MB/s` |
| **Interrupt-Driven I/O** | `11,180` | `3,500` | `0` | `32` | `6,240` | `873.49 MB/s` |
| **DMA (Burst Mode)** | **`1,318`** | **`54`** | `1,024` | `1` | **`8,662`** (`9.04x`) | **`7,409.43 MB/s`** |
| **DMA (Cycle-Stealing)** | `2,342` | **`54`** | `1,024` | `1` | **`8,662`** (`9.04x`) | `4,169.78 MB/s` |

**Table 9: Multi-Core Parallel Booking & MESI Coherence Scaling (`2,500` Requests)**

| Cores | Aggregate L1 Hit Ratio | Parallel Speedup | MESI Coherence Misses | Throughput (`kRPS`) |
| :---: | :---: | :---: | :---: | :---: |
| `1 Core` | `24.04%` | `1.00x` | `0` | `48,191.8` |
| `2 Cores` | `24.64%` | `1.99x` | `59` | `93,554.5` |
| `4 Cores` | `22.08%` | `3.75x` | `154` | `164,322.3` |
| `8 Cores` | `19.52%` | `7.38x` | `252` | `285,936.5` |
| `12 Cores` | `16.96%` | `11.05x` | `262` | `385,493.1` |

### 6.5 Discussion
- **Associativity & Capacity**: Eliminating set collisions via 4-way/8-way associativity drops conflict misses from `313` (Direct-Mapped) to `76` (8-Way) and `0` (Fully-Associative). Expanding L1 capacity from `512 B` to `16 KB` raises L1 hit ratio over 7× (`7.07%` → `52.83%`) as capacity misses drop from `1,958` to `300`.
- **DMA Efficiency**: Offloading 4 KB PNR/seat-map storage writes to DMA reduces direct CPU busy overhead from `9,740` cycles (PIO) to `54` cycles (`9.04x` CPU efficiency gain).
- **Live Portal Validation**: During real interactive bookings on `BharatRail`, sequential seat-map scans and repeated train/PNR lookups achieved **`83.87%` L1 Hit Ratio**, **`97.95%` TLB Hit Rate**, and **`8,620` DMA cycles saved** across 16 live user actions.

---

## 7. Project Demonstration (Live Platform Screenshots)

### 7.1 Interactive Railway Booking & Payment Portal (`BharatRail`)

![Figure 1: Live Train Search, Route Filter, Quota Selector & Real-Time Class Availability](screenshots/01_train_search.png)
*Figure 1: Journey planner and live train availability cards (`12002 Bhopal Shatabdi`, `22436 Vande Bharat`, etc.) styled in Mocha Brown, Platinum Silver, and Pale Lavender glassmorphism.*

![Figure 2: Interactive Indian Railways Coach & Berth Floorplan Selector](screenshots/02_coach_seat_map.png)
*Figure 2: Interactive Coach `B1` (`19/32` available) 8-berth bay layout (`LB`, `MB`, `UB`, `SL`, `SU`) with selected berths `B1-5 (MB)` and `B1-7 (SL)` and live fare preview.*

![Figure 3: Secure Multi-Mode Payment Gateway & Live IEEE 754 Fare Ledger](screenshots/03_payment_portal.png)
*Figure 3: Four-tab Payment Portal (`UPI/QR`, `Credit/Debit Card`, `Net Banking`, `Rail eWallet`) with 5-minute atomic seat-lock countdown (`04:59`) and IEEE 754 FP32 hex ledger (`0x4587A333`).*

![Figure 4: Official Printable Electronic Reservation Slip (ERS) with 10-Digit PNR](screenshots/04_eticket_ers.png)
*Figure 4: Confirmed E-Ticket (`PNR: 4969354642`) showing Passenger Manifest (`CNF`), Coach/Berth assignments, and Payment Transaction Audit Log (`IRTX...`).*

![Figure 5: My Bookings, PNR Enquiry & Instant Cancellation Refund Console](screenshots/05_my_bookings_pnr.png)
*Figure 5: Persistent SQLite PNR lookup (`PNR: 6969874956`) with berth-release cancellation and recent server bookings table.*

### 7.2 COA Memory Subsystem Telemetry & Workbench

![Figure 6: Live Portal Hardware Telemetry Stream & Stress-Test Overview](screenshots/06_coa_telemetry_pipeline.png)
*Figure 6: Live hardware probes triggered by user bookings (`SEARCH_TRAINS`, `LOAD_SEATMAP`, `HOLD_BERTHS`, `PAYMENT_COMMIT`, `PNR_ENQUIRY`) showing `83.87%` L1 hit ratio and `97.95%` TLB hit rate.*

![Figure 7: Cache Design Evaluation Sweep, 3Cs Breakdown & Set/Way Matrix](screenshots/07_cache_sweeps_3cs.png)
*Figure 7: Associativity sweep chart (Hit Ratio vs AMAT), Compulsory/Capacity/Conflict miss breakdown, and live L1 Set/Way valid & dirty bit inspector.*

![Figure 8: Virtual Memory TLB State & Page Table Inspector](screenshots/08_virtual_memory_tlb.png)
*Figure 8: Associative TLB (`83.37%` hit rate), Page Fault rate (`1.67%`), and resident VPN → PFN Page Table entries.*

![Figure 9: IEEE 754 FP32 Rail Fee Processor & 32-Bit Register Visualizer](screenshots/09_ieee754_fee_alu.png)
*Figure 9: Bit-level Sign (`1b`), Exponent (`8b`), and Mantissa (`23b`) register display for Total Fare (`0x45751F99`) and GST (`0x43391333`) with rounding comparison.*

![Figure 10: I/O Interfacing (PIO vs Interrupt vs DMA Burst & Cycle-Stealing) & Parallel Cores](screenshots/10_dma_parallel_cores.png)
*Figure 10: Animated bus-timing comparison showing `9.04x` CPU cycle efficiency via DMA (`8,662` cycles saved) alongside multi-core MESI contention.*

![Figure 11: Interactive CircuitVerse Tag Comparator & CPUlator Assembly Browser](screenshots/11_hardware_circuitverse_assembly.png)
*Figure 11: Gate-level XNOR/AND/OR Cache Tag Comparator simulator and built-in viewer/downloader for `.cv`, `.s`, and `.ino` hardware artifacts.*

---

## 8. Conclusion & Future Scope

The project successfully demonstrates how Computer Organization and Architecture principles—cache mapping/replacement, virtual memory TLB/paging, IEEE 754 single-precision arithmetic, DMA storage offloading, and multi-core MESI coherence—directly govern the performance and correctness of a real-world Indian Rail ticketing server. By uniting a quantitative COA simulation engine with a production-ready SQLite-backed booking and payment portal (`BharatRail`), CircuitVerse logic blocks, and CPUlator ARMv7 assembly kernels, every theoretical metric is directly observable during live ticket transactions.

### Future Scope
- **Non-Blocking Caches (MSHR)** and hardware stride prefetchers for sequential coach arrays.
- **Multi-Level Page Tables (4-level x86-64 / ARMv8)** and 2-level TLB hierarchies.
- **Distributed Redis / Multi-Node Sharded Booking Queues** with real payment webhook integration.

---

## 9. References
1. J. L. Hennessy and D. A. Patterson, *Computer Architecture: A Quantitative Approach*, 6th ed., Morgan Kaufmann, 2017.
2. D. A. Patterson and J. L. Hennessy, *Computer Organization and Design: ARM Edition*, Morgan Kaufmann.
3. C. Hamacher, Z. Vranesic, and S. Zaky, *Computer Organization and Embedded Systems*, 6th ed., McGraw-Hill, 2012.
4. IEEE Standard for Floating-Point Arithmetic, *IEEE Std 754-2019*, 2019.
5. D. Goldberg, "What every computer scientist should know about floating-point arithmetic," *ACM Computing Surveys*, vol. 23, no. 1, pp. 5–48, 1991.
6. CircuitVerse (`https://circuitverse.org`), CPUlator (`https://cpulator.01xz.net`), Autodesk Tinkercad Circuits (`https://www.tinkercad.com/circuits`).

---

## 10. Individual Contribution Declaration

We declare that the work reported here was carried out jointly by the team members listed below, and that the individual contributions and percentages stated are true and correct.

| Name | Role | Contribution | % Contribution | Signature |
| :--- | :--- | :--- | :---: | :--- |
| [Student 1] | Cache & VM Architect | L1/L2 cache hierarchy, 3Cs, AMAT, TLB & Page Table engine | 25% | |
| [Student 2] | Arithmetic & I/O Lead | Bit-level IEEE 754 FP32 ALU, Fee/Refund processor, PIO/IRQ/DMA models | 25% | |
| [Student 3] | Ticketing & Parallel Lead | SQLite WAL booking/payment backend, MESI multi-core engine, 18 Pytest tests | 25% | |
| [Student 4] | UI & Hardware Integration | Glassmorphism UI, Live Telemetry, CircuitVerse, CPUlator ARMv7, Tinkercad | 25% | |
| **Total** | | | **100%** | |

**Date:** ________________________ &nbsp;&nbsp;&nbsp;&nbsp; **Faculty Signature:** ________________________
