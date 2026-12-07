@ =============================================================================
@ CPUlator ARMv7 Assembly: IEEE 754 Single-Precision Rail Fare + Tatkal + GST
@ Target: CPUlator ARMv7 (with VFPv3 FPU)
@ Calculates: Total = (BaseFare + TatkalSurcharge) * 1.05 (5% AC GST)
@ Unpacks IEEE 754 FP32 fields from final total into registers:
@   R0 = Raw 32-bit IEEE 754 representation
@   R1 = Sign bit (1 bit)
@   R2 = Biased Exponent (8 bits, bias = 127)
@   R3 = Mantissa (23 bits)
@ =============================================================================
.global _start

.section .data
base_fare_f32:    .float 1450.75
tatkal_rate_f32:  .float 0.30
tatkal_cap_f32:   .float 400.00
gst_mult_f32:     .float 1.05
result_bits:      .word  0

.section .text
_start:
    LDR R4, =base_fare_f32
    VLDR.F32 S0, [R4]        @ S0 = 1450.75

    LDR R4, =tatkal_rate_f32
    VLDR.F32 S1, [R4]        @ S1 = 0.30
    VMUL.F32 S2, S0, S1      @ S2 = raw Tatkal = 435.225

    LDR R4, =tatkal_cap_f32
    VLDR.F32 S3, [R4]        @ S3 = 400.00 (IRCTC 3A Tatkal cap)
    VCMP.F32 S2, S3
    VMRS APSR_nzcv, FPSCR
    VMOVGT.F32 S2, S3        @ Clamp Tatkal surcharge to 400.00

    VADD.F32 S4, S0, S2      @ S4 = 1450.75 + 400.00 = 1850.75
    LDR R4, =gst_mult_f32
    VLDR.F32 S5, [R4]        @ S5 = 1.05
    VMUL.F32 S6, S4, S5      @ S6 = Total payable with 5% GST (~1943.2875)

    VMOV R0, S6              @ Move IEEE 754 FP32 bits into ARM core register R0
    LDR R4, =result_bits
    STR R0, [R4]

    @ Extract Sign, Exponent, and Mantissa bit fields
    LSR R1, R0, #31          @ R1 = Sign bit (0)
    LSR R2, R0, #23
    AND R2, R2, #0xFF        @ R2 = Biased Exponent
    LDR R5, =0x007FFFFF
    AND R3, R0, R5           @ R3 = 23-bit Mantissa

halt:
    B halt
