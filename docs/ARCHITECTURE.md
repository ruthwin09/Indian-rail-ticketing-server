# Architecture & Subsystem Design

## 1. End-to-End Request Pipeline
Every Indian Rail booking memory request flows through a cohesive Computer Organization & Architecture (COA) pipeline:

```
Workload Trace (Normal / 10 AM Tatkal)
   │  [Core ID, Virtual Address, Read/Write, Category, Train No]
   ▼
Virtual Memory Manager (simulator/virtual_memory.py)
   │  VA = [ VPN | Page Offset ]
   │  ├── TLB Probe (LRU/FIFO) ──► Hit (1 cyc)
   │  └── TLB Miss ──► Page Table Walk (20 cyc)
   │         ├── Resident ──► Update TLB
   │         └── Page Fault ──► FIFO/LRU Frame Replacement (+5000 cyc swap)
   ▼
Physical Address ──► Multi-Level Cache Hierarchy (simulator/cache.py)
   │  PA = [ Tag | Set Index | Block Offset ]
   │  ├── L1 Cache (Direct / N-Way / Full, LRU/FIFO/Random, WB/WT)
   │  ├── L2 Cache (Shared inclusive/lookaside level)
   │  └── Main Memory DRAM (+100 cyc)
   ▼
Parallel Coherence & Contention (simulator/parallel.py)
   │  Private L1 per Core + Shared L2 + MESI Write-Invalidate Tracking
   ▼
IEEE 754 FP32 Fee ALU (simulator/ieee754.py) & DMA Controller (simulator/io_dma.py)
```

## 2. Key Design Decisions
- **True 3Cs Miss Classification**: `CacheLevel` runs a shadow fully-associative LRU cache of identical block capacity alongside the configured set-associative cache, accurately separating **Compulsory**, **Capacity**, and **Conflict** misses.
- **Bit-Level IEEE 754 ALU**: Instead of delegating to native Python floats, `simulator/ieee754.py` unpacks Sign (1 bit), Biased Exponent (8 bits), and Significand (24 bits incl. hidden bit), performs integer alignment with Guard/Round/Sticky bits, and enforces all 4 IEEE 754 rounding modes (`round_nearest_even`, `round_toward_zero`, `round_toward_pos_inf`, `round_toward_neg_inf`) while comparing against `Decimal` ground truth.
- **Zero-Build Glassmorphism Frontend**: Static ES6 modules + custom SVG charts served directly by FastAPI, eliminating frontend build fragility while preserving crisp responsiveness.
