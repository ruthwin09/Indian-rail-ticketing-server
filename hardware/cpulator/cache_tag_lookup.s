@ =============================================================================
@ CPUlator ARMv7 Assembly: Indian Rail Seat-Map Cache Tag Lookup & Hit Counter
@ Target: CPUlator ARMv7 (DE1-SoC / Generic ARMv7)
@ Models: 1 KB Direct-Mapped Cache, 64B Block Size (16 Sets)
@   - Offset bits [5:0]   (6 bits)
@   - Index  bits [9:6]   (4 bits -> 16 sets)
@   - Tag    bits [31:10] (22 bits)
@ Output: R8 = Cache Hits, R9 = Cache Misses
@ =============================================================================
.global _start

.section .data
trace_addrs:
    .word 0x00040000    @ Train 12951 seat-map start (Miss - compulsory)
    .word 0x00040010    @ Same 64B cache line!       (Hit  - spatial locality)
    .word 0x00040024    @ Same 64B cache line!       (Hit  - spatial locality)
    .word 0x00040400    @ Maps to Set 0, diff Tag    (Miss - conflict)
    .word 0x00040010    @ Evicted earlier!           (Miss - conflict)
    .word 0x000C0040    @ PNR enquiry hot block      (Miss - compulsory)
    .word 0x000C0048    @ Same PNR block             (Hit)
    .word 0x000C004C    @ Same PNR block             (Hit)
trace_len:
    .word 8

@ 16 cache sets: each entry stores [valid_flag (1 bit) | tag (bits 31:1)]
cache_tags:
    .space 64           @ 16 words initialized to 0 (invalid)

.section .text
_start:
    LDR R0, =trace_addrs
    LDR R1, =trace_len
    LDR R1, [R1]        @ R1 = loop counter
    LDR R2, =cache_tags @ R2 = base of tag directory
    MOV R8, #0          @ R8 = Hits
    MOV R9, #0          @ R9 = Misses

loop_trace:
    CMP R1, #0
    BEQ done

    LDR R3, [R0], #4    @ R3 = next 32-bit IRCTC virtual/physical address
    LSR R4, R3, #6      @ R4 = block address (drop 6-bit offset)
    AND R5, R4, #0xF    @ R5 = Set Index (4 bits: 0..15)
    LSR R6, R3, #10     @ R6 = Tag (22 bits)
    ORR R6, R6, #0x80000000 @ Set Valid bit (MSB = 1) for tag-table comparison

    LDR R7, [R2, R5, LSL #2] @ Load stored [valid|tag] for Set R5
    CMP R7, R6          @ Tag comparator (Valid && Tag Match)
    BEQ is_hit

is_miss:
    ADD R9, R9, #1      @ Increment Misses
    STR R6, [R2, R5, LSL #2] @ Install new tag + valid bit into set
    B next_iter

is_hit:
    ADD R8, R8, #1      @ Increment Hits

next_iter:
    SUB R1, R1, #1
    B loop_trace

done:
    @ R8 holds Cache Hits (4), R9 holds Cache Misses (4)
    B done
