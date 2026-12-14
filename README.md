# RailMitra — Indian Rail Ticketing Server & COA Memory Subsystem Simulator

> **Course:** UE25CS2302 — Computer Organization and Architecture (GM University)  
> **Title:** Simulation and Evaluation of Cache-Memory Hierarchy and Interfacing for Indian Rail Ticketing Servers

An interactive, full-stack Computer Organization & Architecture (COA) simulation testbed modeling how **L1/L2 set-associative caches, virtual memory paging (TLB + Page Table), bit-level IEEE 754 single-precision fee arithmetic, DMA storage interfacing, and multi-core cache coherence** behave under normal and 10 AM Peak Tatkal Indian Rail booking loads.

---

## Visual learning enhancements

The booking interface now uses a **state-driven operation journey** during train searches, coach inventory retrieval, seat holds, and booking/payment submission. Each animation indicates the current request and stops only when its API call succeeds or fails; it does not simulate successful payments. The COA simulator includes an **interactive five-stage memory walkthrough** (CPU → TLB → L1 → L2 → memory/DMA) with stage explanations derived from the actual simulation output. Click any stage to inspect it, or use Replay / Pause. The animations use plain CSS and JavaScript and respect your operating system’s **reduced-motion** preference. No backend endpoint or dependency was added.

## Features Implemented

| Module | Path | Capabilities |
| :--- | :--- | :--- |
| **Live Rail Booking & Payment** | [`ticketing/service.py`](ticketing/service.py), [`ticketing/database.py`](ticketing/database.py) | SQLite WAL persistence, station/train/coach catalog, atomic berth holds (5-min TTL), UPI/Card/NetBanking/eWallet payment gateway, 10-digit PNR ERS generation, and full/partial cancellation refunds. |
| **Live COA Portal Telemetry** | [`ticketing/telemetry.py`](ticketing/telemetry.py) | Hooks every real train search, seat-map scan, berth lock, PNR lookup, and payment commit directly into the live L1/L2 Cache, TLB, IEEE 754 ALU & DMA tracker. |
| **Workload Generator** | [`simulator/workload.py`](simulator/workload.py) | Normal & Peak Tatkal synthetic traces across hot trains (`12951`, `12002`, `22436`, `12260`, `12622`), sequential coach seat-maps, repeated PNR enquiries, and booking TX commits. |
| **Multi-Level Cache** | [`simulator/cache.py`](simulator/cache.py) | Configurable L1 & L2 size, block size, Direct-Mapped / N-Way / Fully-Associative mapping, `LRU` / `FIFO` / `Random` replacement, `write-back` / `write-through`, Hill & Smith 3Cs miss classification, AMAT. |
| **Virtual Memory & TLB** | [`simulator/virtual_memory.py`](simulator/virtual_memory.py) | Configurable VA space, physical RAM frames, page size, associative TLB (`LRU`/`FIFO`), page-fault handling, `LRU`/`FIFO` page replacement with dirty swap tracking. |
| **IEEE 754 FP32 ALU** | [`simulator/ieee754.py`](simulator/ieee754.py) | True bit-level Sign/Exponent/Mantissa arithmetic (`add`, `sub`, `mul`, `div`) with Guard/Round/Sticky bits, 4 rounding modes, exact `Decimal` error comparison, IRCTC fare/GST/Tatkal/refund calculator, and overflow/underflow/div0/NaN traps. |
| **I/O & DMA Controller** | [`simulator/io_dma.py`](simulator/io_dma.py) | Programmed I/O (PIO polling), Interrupt-Driven I/O, DMA Burst Mode, and DMA Cycle-Stealing with CPU cycles saved and bus-timing timelines. |
| **Multi-Core Parallel** | [`simulator/parallel.py`](simulator/parallel.py) | 1–16 cores with private L1 caches, shared L2 contention, MESI write-invalidate coherence misses, per-core CPI, and throughput. |
| **Integrated Engine & Sweeps** | [`simulator/engine.py`](simulator/engine.py) | End-to-end simulation pipeline, parameter sweeps (`associativity`, `l1_size`, `block_size`, `replacement_policy`, `num_cores`), and CircuitVerse gate-level tag comparator evaluator. |
| **REST API & Glassmorphism UI** | [`api/server.py`](api/server.py), [`frontend/`](frontend/index.html) | FastAPI server + frosted Glassmorphism Web UI in **Mocha Brown (`#6F4E37`)**, **Platinum Silver (`#E5E4E2`)**, and **Pale Lavender (`#E6E0F0`)**. |
| **CLI Interface** | [`cli.py`](cli.py) | Menu-driven and `--json` command-driven simulator interface. |
| **Hardware & Assembly** | [`hardware/`](hardware/) | CircuitVerse `.cv` circuits, CPUlator ARMv7 `.s` assembly programs, and Tinkercad Arduino `.ino` monitor. |
| **Report & Docs** | [`docs/PROJECT_REPORT.md`](docs/PROJECT_REPORT.md) | Complete 10-section PBL report + Individual Contribution table. |

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Launch the Interactive Glassmorphism Web UI
```bash
python main.py --host 127.0.0.1 --port 8000
```
Open **http://127.0.0.1:8000** in your browser (API docs available at `/docs`).

### 3. Run the Menu / Command CLI
```bash
# Interactive menu
python cli.py

# Batch JSON evaluation
python cli.py --mode peak_tatkal --requests 2000 --l1-size 2048 --l1-assoc 4 --cores 4 --json
```

### 4. Run the Automated Test Suite
```bash
python -m pytest -v
```

---

## Project Structure
```text
├── api/
│   └── server.py               # FastAPI REST endpoints & static UI serving
├── docs/
│   ├── ARCHITECTURE.md         # System dataflow & design notes
│   └── PROJECT_REPORT.md       # 10-section COA PBL report template
├── frontend/
│   ├── css/glass.css           # Mocha/Platinum/Lavender glassmorphism theme
│   ├── js/
│   │   ├── api.js              # Backend API client
│   │   ├── app.js              # Interactive dashboard & state controller
│   │   └── charts.js           # Custom SVG diagrams, sweeps & logic gates
│   └── index.html              # Single-page simulator application
├── hardware/
│   ├── circuitverse/           # tag_comparator.cv, fp_adder.cv, dma_controller.cv
│   ├── cpulator/               # ARMv7 assembly (.s) for cache, IEEE 754, DMA
│   └── tinkercad/              # irctc_io_monitor.ino Arduino sketch
├── simulator/
│   ├── cache.py                # Multi-level L1/L2 cache & 3Cs/AMAT
│   ├── engine.py               # Integrated pipeline & design sweeps
│   ├── exceptions.py           # Config, address & FP exception hierarchy
│   ├── ieee754.py              # Bit-level FP32 ALU & rail fare processor
│   ├── io_dma.py               # PIO, Interrupt, DMA Burst & Cycle-Stealing
│   ├── parallel.py             # Multi-core MESI coherence & L2 contention
│   ├── virtual_memory.py       # TLB, Page Table & FIFO/LRU replacement
│   └── workload.py             # Normal & Peak Tatkal trace generator
├── tests/                      # Pytest unit & FastAPI integration tests
├── cli.py                      # Interactive & JSON CLI
├── main.py                     # Uvicorn Web UI launcher
└── requirements.txt
```
