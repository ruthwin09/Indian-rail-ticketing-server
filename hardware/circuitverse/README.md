# CircuitVerse Hardware Blocks — Indian Rail Ticketing Server (COA)

These CircuitVerse (`.cv`) schematics implement the three core hardware building blocks specified in the UE25CS2302 PBL guidelines:

1. **Tag Comparator (`tag_comparator.cv`)**
   - Equation: `Way_Hit = Valid_Bit AND (AND_reduce(CPU_Tag XNOR Way_Tag))`
   - Combined across N ways via an N-input `OR` gate (`Hit = Way0_Hit OR Way1_Hit OR ...`).
   - Also testable live inside the Web UI under **CircuitVerse & Assembly**.

2. **IEEE 754 Single-Precision FP Adder (`fp_adder.cv`)**
   - Stage 1: Exponent subtraction (`ExpA - ExpB`) computes alignment shift count.
   - Stage 2: Barrel shifter aligns smaller mantissa (`1.M`).
   - Stage 3: Significand Adder/Subtractor computes sum/difference.
   - Stage 4: Leading-Zero Detector + Normalizer + Round-Nearest-Even unit updates Exponent & Mantissa.

3. **DMA Controller FSM (`dma_controller.cv`)**
   - Inputs: `START_XFER`, `BUS_GRANT (BG)`, `BCR_ZERO` (Byte Counter == 0).
   - Logic:
     - `BUS_REQ = START_XFER AND (NOT BCR_ZERO)`
     - `DMA_WR_EN = BUS_REQ AND BUS_GRANT`
     - `IRQ_DONE = BCR_ZERO`
