@ =============================================================================
@ CPUlator ARMv7 Assembly: Programmed I/O Polling vs DMA Descriptor Transfer
@ Target: CPUlator ARMv7
@ Compares CPU cycle overhead of copying a 64-word (256B) seat-map block via:
@   1) Programmed I/O (CPU polls status & copies word-by-word) -> R6 cycles
@   2) DMA Controller (CPU writes SAR/DAR/BCR/CTRL descriptors) -> R7 cycles
@   Output: R8 = CPU cycles saved by DMA
@ =============================================================================
.global _start

.section .data
src_seatmap:   .space 256
dst_storage:   .space 256
dma_regs:      .space 16     @ [0]=SAR, [4]=DAR, [8]=BCR, [12]=CTRL

.section .text
_start:
    @ --- Phase 1: Simulate Programmed I/O (PIO) ---
    LDR R0, =src_seatmap
    LDR R1, =dst_storage
    MOV R2, #64              @ 64 words = 256 bytes
    MOV R6, #0               @ R6 = PIO CPU cycle counter

pio_loop:
    CMP R2, #0
    BEQ dma_phase
    @ Simulate 3 status-register poll checks per word (device ready wait)
    MOV R3, #3
pio_poll:
    ADD R6, R6, #4           @ Status read + branch cycle cost
    SUBS R3, R3, #1
    BNE pio_poll

    LDR R4, [R0], #4         @ CPU reads word
    STR R4, [R1], #4         @ CPU writes word
    ADD R6, R6, #4           @ Load/Store + loop control cycles
    SUB R2, R2, #1
    B pio_loop

    @ --- Phase 2: Simulate DMA Controller Setup ---
dma_phase:
    LDR R5, =dma_regs
    LDR R0, =src_seatmap
    LDR R1, =dst_storage
    MOV R2, #256             @ Byte Count Register (BCR)
    MOV R3, #0x01            @ Burst Mode + Start bit

    STR R0, [R5, #0]         @ Program DMA Source Address Register (SAR)
    STR R1, [R5, #4]         @ Program DMA Dest Address Register (DAR)
    STR R2, [R5, #8]         @ Program DMA Byte Count Register (BCR)
    STR R3, [R5, #12]        @ Trigger DMA Controller (CTRL)

    MOV R7, #24              @ CPU descriptor setup (24 cyc)
    ADD R7, R7, #30          @ + single DMA completion ISR (30 cyc) = 54 cyc

    SUB R8, R6, R7           @ R8 = CPU cycles saved by DMA (~970 cycles)

done:
    B done
