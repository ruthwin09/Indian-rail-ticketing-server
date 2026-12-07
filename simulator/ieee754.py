"""Bit-level IEEE 754 Single-Precision (32-bit) ALU and Indian Rail Fee Processor.

Implements:
- Exact 32-bit Sign | Exponent (8-bit, bias 127) | Mantissa (23-bit) encoding/decoding
- Bit-level FP32 addition, subtraction, multiplication, and division with Guard, Round, Sticky bits
- Four IEEE 754 rounding modes: round_nearest_even, round_toward_zero,
  round_toward_pos_inf, round_toward_neg_inf
- Overflow, underflow, division-by-zero, subnormal, infinity, and NaN flag/exception handling
- Indian Rail Fare, GST, Tatkal Surcharge, and Cancellation Refund calculation with
  exact Decimal ground-truth rounding-error comparison across modes
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, getcontext
import math
import struct
from typing import Literal

from simulator.exceptions import (
    FloatingPointDivisionByZeroError,
    FloatingPointInvalidOperationError,
    FloatingPointOverflowError,
    FloatingPointUnderflowError,
    InvalidConfigurationError,
)

getcontext().prec = 50

RoundingMode = Literal[
    "round_nearest_even",
    "round_toward_zero",
    "round_toward_pos_inf",
    "round_toward_neg_inf",
]

VALID_ROUNDING_MODES: tuple[RoundingMode, ...] = (
    "round_nearest_even",
    "round_toward_zero",
    "round_toward_pos_inf",
    "round_toward_neg_inf",
)

EXP_BIAS = 127
EXP_MAX = 255
MANTISSA_BITS = 23
HIDDEN_BIT = 1 << MANTISSA_BITS  # 0x800000

RAIL_CLASSES = {
    "SL": {"name": "Sleeper (SL)", "gst_rate": 0.0, "tatkal_rate": 0.10, "tatkal_min": 100.0, "tatkal_max": 200.0, "clerkage": 120.0},
    "3A": {"name": "AC 3 Tier (3A)", "gst_rate": 0.05, "tatkal_rate": 0.30, "tatkal_min": 300.0, "tatkal_max": 400.0, "clerkage": 180.0},
    "2A": {"name": "AC 2 Tier (2A)", "gst_rate": 0.05, "tatkal_rate": 0.30, "tatkal_min": 400.0, "tatkal_max": 500.0, "clerkage": 200.0},
    "1A": {"name": "AC First Class (1A)", "gst_rate": 0.05, "tatkal_rate": 0.30, "tatkal_min": 400.0, "tatkal_max": 500.0, "clerkage": 240.0},
    "CC": {"name": "AC Chair Car (CC)", "gst_rate": 0.05, "tatkal_rate": 0.30, "tatkal_min": 125.0, "tatkal_max": 225.0, "clerkage": 180.0},
    "EC": {"name": "Executive Chair (EC)", "gst_rate": 0.05, "tatkal_rate": 0.30, "tatkal_min": 400.0, "tatkal_max": 500.0, "clerkage": 240.0},
}


@dataclass
class FPFlags:
    overflow: bool = False
    underflow: bool = False
    inexact: bool = False
    div_by_zero: bool = False
    invalid_op: bool = False

    def merge(self, other: "FPFlags") -> None:
        self.overflow = self.overflow or other.overflow
        self.underflow = self.underflow or other.underflow
        self.inexact = self.inexact or other.inexact
        self.div_by_zero = self.div_by_zero or other.div_by_zero
        self.invalid_op = self.invalid_op or other.invalid_op


@dataclass
class FP32Decoded:
    bits: int
    sign: int
    exponent_biased: int
    exponent_unbiased: int | None
    mantissa: int
    category: str
    value: float
    hex_str: str
    binary_grouped: str

    def to_dict(self) -> dict:
        d = asdict(self)
        if math.isnan(d["value"]):
            d["value_str"] = "NaN"
            d["value"] = None
        elif math.isinf(d["value"]):
            d["value_str"] = "+Inf" if d["value"] > 0 else "-Inf"
            d["value"] = None
        else:
            d["value_str"] = f"{d['value']:.8g}"
        return d


def decode_fp32_bits(bits: int) -> FP32Decoded:
    """Decode a 32-bit unsigned integer into IEEE 754 single-precision fields."""
    bits &= 0xFFFFFFFF
    sign = (bits >> 31) & 1
    exp = (bits >> 23) & 0xFF
    mant = bits & 0x7FFFFF

    if exp == 0xFF:
        category = "nan" if mant != 0 else "infinity"
        unbiased = None
    elif exp == 0:
        category = "zero" if mant == 0 else "subnormal"
        unbiased = -126
    else:
        category = "normal"
        unbiased = exp - EXP_BIAS

    val = struct.unpack(">f", struct.pack(">I", bits))[0]
    b_str = f"{bits:032b}"
    grouped = f"{b_str[0]} | {b_str[1:9]} | {b_str[9:]}"

    return FP32Decoded(
        bits=bits,
        sign=sign,
        exponent_biased=exp,
        exponent_unbiased=unbiased,
        mantissa=mant,
        category=category,
        value=val,
        hex_str=f"0x{bits:08X}",
        binary_grouped=grouped,
    )


def _should_round_up(sign: int, lsb: int, guard: int, sticky: int, mode: RoundingMode) -> bool:
    if guard == 0 and sticky == 0:
        return False
    if mode == "round_nearest_even":
        if guard == 1:
            if sticky == 1 or lsb == 1:
                return True
        return False
    if mode == "round_toward_zero":
        return False
    if mode == "round_toward_pos_inf":
        return sign == 0
    if mode == "round_toward_neg_inf":
        return sign == 1
    raise InvalidConfigurationError(f"Unknown rounding mode '{mode}'.")


def _pack_from_exact(
    sign: int,
    unbiased_exp: int,
    sig_int: int,
    extra_bits: int,
    mode: RoundingMode,
    flags: FPFlags,
    trap_exceptions: bool = False,
) -> int:
    """Normalize and round an extended positive significand into IEEE 754 FP32 bits.

    `sig_int` represents `sig_int * 2^(unbiased_exp - 23 - extra_bits)`.
    """
    if sig_int == 0:
        return (sign << 31)

    target_shift = MANTISSA_BITS + extra_bits
    bit_len = sig_int.bit_length()
    shift_delta = (bit_len - 1) - target_shift
    exp = unbiased_exp + shift_delta

    # Shift so the leading 1 sits at bit position `MANTISSA_BITS` (with guard/sticky tracked)
    total_right_shift = (bit_len - 1) - MANTISSA_BITS

    if exp < -126:
        # Subnormal or underflow
        underflow_shift = -126 - exp
        total_right_shift += underflow_shift
        exp = -126
        is_subnormal_target = True
    else:
        is_subnormal_target = False

    if total_right_shift > 0:
        if total_right_shift > bit_len + 2:
            # Extremely small -> all shifted into sticky
            main = 0
            guard = 0
            sticky = 1
        else:
            main = sig_int >> total_right_shift
            guard = (sig_int >> (total_right_shift - 1)) & 1
            sticky_mask = (1 << (total_right_shift - 1)) - 1
            sticky = 1 if (sig_int & sticky_mask) != 0 else 0
    elif total_right_shift < 0:
        main = sig_int << (-total_right_shift)
        guard = 0
        sticky = 0
    else:
        main = sig_int
        guard = 0
        sticky = 0

    if guard or sticky:
        flags.inexact = True

    if _should_round_up(sign, main & 1, guard, sticky, mode):
        main += 1
        if not is_subnormal_target and main >= (1 << (MANTISSA_BITS + 1)):
            main >>= 1
            exp += 1
        elif is_subnormal_target and main >= HIDDEN_BIT:
            # Promoted from subnormal to smallest normal
            is_subnormal_target = False
            exp = -126

    # Check overflow (>= 128 unbiased -> biased >= 255)
    if exp > 127:
        flags.overflow = True
        flags.inexact = True
        if trap_exceptions:
            raise FloatingPointOverflowError(
                "IEEE 754 FP32 overflow: magnitude exceeds max finite float32 (~3.4028e38).",
                {"sign": sign, "exponent": exp},
            )
        if mode == "round_toward_zero" or (mode == "round_toward_pos_inf" and sign == 1) or (mode == "round_toward_neg_inf" and sign == 0):
            return (sign << 31) | (0xFE << 23) | 0x7FFFFF  # max finite
        return (sign << 31) | (0xFF << 23)  # +/- Infinity

    if is_subnormal_target:
        if main == 0:
            flags.underflow = True
            if trap_exceptions:
                raise FloatingPointUnderflowError(
                    "IEEE 754 FP32 underflow to zero.",
                    {"sign": sign, "exponent": exp},
                )
            return sign << 31
        if flags.inexact:
            flags.underflow = True
            if trap_exceptions:
                raise FloatingPointUnderflowError(
                    "IEEE 754 FP32 subnormal underflow with precision loss.",
                    {"sign": sign, "mantissa": main},
                )
        return (sign << 31) | (main & 0x7FFFFF)

    biased_exp = exp + EXP_BIAS
    return (sign << 31) | ((biased_exp & 0xFF) << 23) | (main & 0x7FFFFF)


def float_to_fp32_bits(
    value: float,
    mode: RoundingMode = "round_nearest_even",
    trap_exceptions: bool = False,
) -> tuple[int, FPFlags]:
    """Convert a Python float64 into IEEE 754 FP32 bits under the specified rounding mode."""
    if mode not in VALID_ROUNDING_MODES:
        raise InvalidConfigurationError(f"Invalid rounding mode '{mode}'.")
    flags = FPFlags()
    if math.isnan(value):
        flags.invalid_op = True
        if trap_exceptions:
            raise FloatingPointInvalidOperationError("NaN encountered in FP32 conversion.")
        return 0x7FC00000, flags
    sign = 1 if math.copysign(1.0, value) < 0 else 0
    if math.isinf(value):
        return (sign << 31) | (0xFF << 23), flags
    if value == 0.0:
        return sign << 31, flags

    # Use frexp to get exact binary mantissa & exponent from IEEE 754 double
    m_frac, exp2 = math.frexp(abs(value))  # abs(val) = m_frac * 2^exp2, m_frac in [0.5, 1)
    sig53 = int(m_frac * (1 << 53))
    # sig53 * 2^(exp2 - 53) = (sig53 / 2^52) * 2^(exp2 - 1), where sig53/2^52 is in [1, 2)
    unbiased_exp = exp2 - 1
    bits = _pack_from_exact(
        sign=sign,
        unbiased_exp=unbiased_exp,
        sig_int=sig53,
        extra_bits=29,
        mode=mode,
        flags=flags,
        trap_exceptions=trap_exceptions,
    )
    return bits, flags


def _unpack_operand(bits: int) -> tuple[int, int, int, str]:
    """Return (sign, unbiased_exp, full_24bit_sig, category)."""
    d = decode_fp32_bits(bits)
    if d.category == "normal":
        return d.sign, d.exponent_unbiased or 0, HIDDEN_BIT | d.mantissa, "normal"
    if d.category == "subnormal":
        return d.sign, -126, d.mantissa, "subnormal"
    return d.sign, 0, d.mantissa, d.category


def fp32_add(
    a_bits: int,
    b_bits: int,
    mode: RoundingMode = "round_nearest_even",
    trap_exceptions: bool = False,
) -> tuple[int, FPFlags]:
    """Bit-level IEEE 754 single-precision addition."""
    flags = FPFlags()
    sa, ea, ma, ca = _unpack_operand(a_bits)
    sb, eb, mb, cb = _unpack_operand(b_bits)

    if ca == "nan" or cb == "nan":
        flags.invalid_op = True
        if trap_exceptions:
            raise FloatingPointInvalidOperationError("NaN operand in FP32 addition.")
        return 0x7FC00000, flags

    if ca == "infinity" or cb == "infinity":
        if ca == "infinity" and cb == "infinity" and sa != sb:
            flags.invalid_op = True
            if trap_exceptions:
                raise FloatingPointInvalidOperationError("Inf - Inf is undefined (NaN).")
            return 0x7FC00000, flags
        res_s = sa if ca == "infinity" else sb
        return (res_s << 31) | (0xFF << 23), flags

    if ca == "zero":
        return (b_bits & 0xFFFFFFFF), flags
    if cb == "zero":
        return (a_bits & 0xFFFFFFFF), flags

    # Align exponents with 32 extra precision bits to preserve guard/round/sticky exactly
    EXTRA = 32
    if ea < eb:
        sa, sb = sb, sa
        ea, eb = eb, ea
        ma, mb = mb, ma

    shift = ea - eb
    ma_ext = ma << EXTRA
    if shift > 64:
        mb_ext = 1 if mb != 0 else 0  # sticky bit preserved
    else:
        mb_ext = (mb << EXTRA) >> shift
        if shift > EXTRA and ((mb << EXTRA) & ((1 << shift) - 1)):
            mb_ext |= 1

    if sa == sb:
        res_sig = ma_ext + mb_ext
        res_sign = sa
    else:
        if ma_ext >= mb_ext:
            res_sig = ma_ext - mb_ext
            res_sign = sa
        else:
            res_sig = mb_ext - ma_ext
            res_sign = sb

    if res_sig == 0:
        res_s = 1 if mode == "round_toward_neg_inf" else 0
        return res_s << 31, flags

    bits = _pack_from_exact(
        sign=res_sign,
        unbiased_exp=ea,
        sig_int=res_sig,
        extra_bits=EXTRA,
        mode=mode,
        flags=flags,
        trap_exceptions=trap_exceptions,
    )
    return bits, flags


def fp32_sub(
    a_bits: int,
    b_bits: int,
    mode: RoundingMode = "round_nearest_even",
    trap_exceptions: bool = False,
) -> tuple[int, FPFlags]:
    return fp32_add(a_bits, b_bits ^ 0x80000000, mode=mode, trap_exceptions=trap_exceptions)


def fp32_mul(
    a_bits: int,
    b_bits: int,
    mode: RoundingMode = "round_nearest_even",
    trap_exceptions: bool = False,
) -> tuple[int, FPFlags]:
    """Bit-level IEEE 754 single-precision multiplication."""
    flags = FPFlags()
    sa, ea, ma, ca = _unpack_operand(a_bits)
    sb, eb, mb, cb = _unpack_operand(b_bits)
    res_sign = sa ^ sb

    if ca == "nan" or cb == "nan":
        flags.invalid_op = True
        if trap_exceptions:
            raise FloatingPointInvalidOperationError("NaN operand in FP32 multiply.")
        return 0x7FC00000, flags

    if (ca == "infinity" and cb == "zero") or (cb == "infinity" and ca == "zero"):
        flags.invalid_op = True
        if trap_exceptions:
            raise FloatingPointInvalidOperationError("0 * Inf is undefined (NaN).")
        return 0x7FC00000, flags

    if ca == "infinity" or cb == "infinity":
        return (res_sign << 31) | (0xFF << 23), flags

    if ca == "zero" or cb == "zero":
        return res_sign << 31, flags

    # Product of two 24-bit significands (with 23 fractional bits each -> 46 fractional bits)
    prod = ma * mb
    res_exp = ea + eb
    bits = _pack_from_exact(
        sign=res_sign,
        unbiased_exp=res_exp,
        sig_int=prod,
        extra_bits=MANTISSA_BITS,
        mode=mode,
        flags=flags,
        trap_exceptions=trap_exceptions,
    )
    return bits, flags


def fp32_div(
    a_bits: int,
    b_bits: int,
    mode: RoundingMode = "round_nearest_even",
    trap_exceptions: bool = False,
) -> tuple[int, FPFlags]:
    """Bit-level IEEE 754 single-precision division."""
    flags = FPFlags()
    sa, ea, ma, ca = _unpack_operand(a_bits)
    sb, eb, mb, cb = _unpack_operand(b_bits)
    res_sign = sa ^ sb

    if ca == "nan" or cb == "nan":
        flags.invalid_op = True
        if trap_exceptions:
            raise FloatingPointInvalidOperationError("NaN operand in FP32 division.")
        return 0x7FC00000, flags

    if (ca == "zero" and cb == "zero") or (ca == "infinity" and cb == "infinity"):
        flags.invalid_op = True
        if trap_exceptions:
            raise FloatingPointInvalidOperationError("0/0 or Inf/Inf is undefined (NaN).")
        return 0x7FC00000, flags

    if cb == "zero":
        flags.div_by_zero = True
        if trap_exceptions:
            raise FloatingPointDivisionByZeroError("Division by zero in FP32 ALU.")
        return (res_sign << 31) | (0xFF << 23), flags

    if ca == "infinity":
        return (res_sign << 31) | (0xFF << 23), flags
    if ca == "zero" or cb == "infinity":
        return res_sign << 31, flags

    EXTRA = 30
    scaled_num = ma << (MANTISSA_BITS + EXTRA)
    quotient, remainder = divmod(scaled_num, mb)
    if remainder != 0:
        quotient |= 1  # sticky bit for exact rounding

    bits = _pack_from_exact(
        sign=res_sign,
        unbiased_exp=ea - eb,
        sig_int=quotient,
        extra_bits=EXTRA,
        mode=mode,
        flags=flags,
        trap_exceptions=trap_exceptions,
    )
    return bits, flags


def _compute_rail_fare_for_mode(
    base_fare: float,
    train_class: str,
    passengers: int,
    is_tatkal: bool,
    convenience_fee: float,
    cancellation_hours_before: float | None,
    mode: RoundingMode,
    trap_exceptions: bool = False,
) -> dict:
    cls_info = RAIL_CLASSES[train_class]
    flags = FPFlags()

    def pack(v: float) -> int:
        b, f = float_to_fp32_bits(v, mode=mode, trap_exceptions=trap_exceptions)
        flags.merge(f)
        return b

    def mul(a: int, b: int) -> int:
        r, f = fp32_mul(a, b, mode=mode, trap_exceptions=trap_exceptions)
        flags.merge(f)
        return r

    def add(a: int, b: int) -> int:
        r, f = fp32_add(a, b, mode=mode, trap_exceptions=trap_exceptions)
        flags.merge(f)
        return r

    def sub(a: int, b: int) -> int:
        r, f = fp32_sub(a, b, mode=mode, trap_exceptions=trap_exceptions)
        flags.merge(f)
        return r

    b_base = pack(base_fare)
    b_pax = pack(float(passengers))
    b_ticket_base = mul(b_base, b_pax)

    # Tatkal surcharge per passenger with IRCTC min/max caps
    if is_tatkal:
        b_tatkal_rate = pack(cls_info["tatkal_rate"])
        b_tatkal_raw = mul(b_base, b_tatkal_rate)
        raw_val = decode_fp32_bits(b_tatkal_raw).value
        if raw_val < cls_info["tatkal_min"]:
            b_tatkal_unit = pack(cls_info["tatkal_min"])
        elif raw_val > cls_info["tatkal_max"]:
            b_tatkal_unit = pack(cls_info["tatkal_max"])
        else:
            b_tatkal_unit = b_tatkal_raw
        b_tatkal_total = mul(b_tatkal_unit, b_pax)
    else:
        b_tatkal_total = pack(0.0)

    b_subtotal = add(b_ticket_base, b_tatkal_total)
    b_gst_rate = pack(cls_info["gst_rate"])
    b_gst = mul(b_subtotal, b_gst_rate)
    b_conv = pack(convenience_fee)
    b_with_gst = add(b_subtotal, b_gst)
    b_total = add(b_with_gst, b_conv)

    # Cancellation refund calculation (if requested)
    b_refund = pack(0.0)
    refund_rule = "No cancellation simulated"
    if cancellation_hours_before is not None:
        if is_tatkal:
            refund_rule = "Confirmed Tatkal: 0% refund (IRCTC rule)"
            b_refund = pack(0.0)
        elif cancellation_hours_before >= 48.0:
            refund_rule = ">= 48h prior: Flat clerkage deducted"
            b_clerk = mul(pack(cls_info["clerkage"]), b_pax)
            b_refund = sub(b_with_gst, b_clerk)
            if decode_fp32_bits(b_refund).value < 0:
                b_refund = pack(0.0)
        elif cancellation_hours_before >= 12.0:
            refund_rule = "12h–48h prior: 25% cancellation deduction"
            b_refund = mul(b_with_gst, pack(0.75))
        elif cancellation_hours_before >= 4.0:
            refund_rule = "4h–12h prior: 50% cancellation deduction"
            b_refund = mul(b_with_gst, pack(0.50))
        else:
            refund_rule = "< 4h prior: 0% refund"
            b_refund = pack(0.0)

    # Exact Decimal ground truth calculation
    d_base = Decimal(str(base_fare))
    d_pax = Decimal(str(passengers))
    d_ticket_base = d_base * d_pax
    if is_tatkal:
        d_tatkal_raw = d_base * Decimal(str(cls_info["tatkal_rate"]))
        d_tatkal_unit = min(max(d_tatkal_raw, Decimal(str(cls_info["tatkal_min"]))), Decimal(str(cls_info["tatkal_max"])))
        d_tatkal_total = d_tatkal_unit * d_pax
    else:
        d_tatkal_total = Decimal("0")
    d_subtotal = d_ticket_base + d_tatkal_total
    d_gst = d_subtotal * Decimal(str(cls_info["gst_rate"]))
    d_with_gst = d_subtotal + d_gst
    d_total = d_with_gst + Decimal(str(convenience_fee))

    if cancellation_hours_before is not None:
        if is_tatkal or cancellation_hours_before < 4.0:
            d_refund = Decimal("0")
        elif cancellation_hours_before >= 48.0:
            d_refund = max(Decimal("0"), d_with_gst - Decimal(str(cls_info["clerkage"])) * d_pax)
        elif cancellation_hours_before >= 12.0:
            d_refund = d_with_gst * Decimal("0.75")
        else:
            d_refund = d_with_gst * Decimal("0.50")
    else:
        d_refund = Decimal("0")

    fp_total_dec = decode_fp32_bits(b_total)
    fp_refund_dec = decode_fp32_bits(b_refund)
    total_err = abs(Decimal(str(fp_total_dec.value)) - d_total) if fp_total_dec.value is not None else Decimal("0")
    refund_err = abs(Decimal(str(fp_refund_dec.value)) - d_refund) if fp_refund_dec.value is not None else Decimal("0")

    # Cycle count model: FP32 mul = 4 cycles, FP32 add/sub = 3 cycles
    alu_cycles = (3 * 4) + (3 * 3) + (4 if cancellation_hours_before is not None else 0)

    return {
        "rounding_mode": mode,
        "components": {
            "ticket_base_fp32": decode_fp32_bits(b_ticket_base).to_dict(),
            "tatkal_surcharge_fp32": decode_fp32_bits(b_tatkal_total).to_dict(),
            "gst_fp32": decode_fp32_bits(b_gst).to_dict(),
            "convenience_fee_fp32": decode_fp32_bits(b_conv).to_dict(),
            "total_fare_fp32": fp_total_dec.to_dict(),
            "refund_fp32": fp_refund_dec.to_dict(),
        },
        "exact_decimal": {
            "ticket_base": float(d_ticket_base),
            "tatkal_surcharge": float(d_tatkal_total),
            "gst": float(d_gst),
            "total_fare": float(d_total),
            "refund": float(d_refund),
        },
        "rounding_error": {
            "total_abs_error_inr": float(total_err),
            "refund_abs_error_inr": float(refund_err),
            "scale_100k_bookings_drift_inr": float(total_err * Decimal("100000")),
        },
        "refund_rule": refund_rule,
        "flags": asdict(flags),
        "alu_cycles": alu_cycles,
    }


def calculate_rail_fare_ieee754(
    base_fare: float = 1450.75,
    train_class: str = "3A",
    passengers: int = 2,
    is_tatkal: bool = True,
    convenience_fee: float = 35.40,
    cancellation_hours_before: float | None = 24.0,
    rounding_mode: RoundingMode = "round_nearest_even",
    trap_exceptions: bool = False,
) -> dict:
    """Calculate Indian Rail fare, GST, Tatkal, and refund using IEEE 754 FP32 with rounding comparison."""
    if train_class not in RAIL_CLASSES:
        raise InvalidConfigurationError(
            f"Unsupported train_class '{train_class}'. Choose from {list(RAIL_CLASSES.keys())}.",
            {"train_class": train_class},
        )
    if passengers < 1 or passengers > 6:
        raise InvalidConfigurationError("passengers must be between 1 and 6.", {"passengers": passengers})
    if base_fare < 0 or convenience_fee < 0:
        raise InvalidConfigurationError("Fare and convenience fee must be non-negative.")
    if rounding_mode not in VALID_ROUNDING_MODES:
        raise InvalidConfigurationError(f"Unsupported rounding_mode '{rounding_mode}'.")

    primary = _compute_rail_fare_for_mode(
        base_fare=base_fare,
        train_class=train_class,
        passengers=passengers,
        is_tatkal=is_tatkal,
        convenience_fee=convenience_fee,
        cancellation_hours_before=cancellation_hours_before,
        mode=rounding_mode,
        trap_exceptions=trap_exceptions,
    )

    comparison = []
    for mode in VALID_ROUNDING_MODES:
        res = _compute_rail_fare_for_mode(
            base_fare=base_fare,
            train_class=train_class,
            passengers=passengers,
            is_tatkal=is_tatkal,
            convenience_fee=convenience_fee,
            cancellation_hours_before=cancellation_hours_before,
            mode=mode,
            trap_exceptions=False,
        )
        comparison.append(
            {
                "rounding_mode": mode,
                "fp32_total": res["components"]["total_fare_fp32"]["value"],
                "fp32_hex": res["components"]["total_fare_fp32"]["hex_str"],
                "exact_total": res["exact_decimal"]["total_fare"],
                "abs_error_inr": res["rounding_error"]["total_abs_error_inr"],
                "drift_100k_tx_inr": res["rounding_error"]["scale_100k_bookings_drift_inr"],
            }
        )

    return {
        "inputs": {
            "base_fare": base_fare,
            "train_class": train_class,
            "class_label": RAIL_CLASSES[train_class]["name"],
            "passengers": passengers,
            "is_tatkal": is_tatkal,
            "convenience_fee": convenience_fee,
            "cancellation_hours_before": cancellation_hours_before,
            "rounding_mode": rounding_mode,
        },
        "primary": primary,
        "rounding_comparison": comparison,
    }


def evaluate_fp32_alu_op(
    operand_a: float,
    operand_b: float,
    operation: Literal["add", "sub", "mul", "div"] = "add",
    rounding_mode: RoundingMode = "round_nearest_even",
    trap_exceptions: bool = True,
) -> dict:
    """Execute a raw IEEE 754 FP32 ALU operation for interactive inspection & exception testing."""
    bits_a, flags_a = float_to_fp32_bits(operand_a, mode=rounding_mode, trap_exceptions=trap_exceptions)
    bits_b, flags_b = float_to_fp32_bits(operand_b, mode=rounding_mode, trap_exceptions=trap_exceptions)

    flags = FPFlags()
    flags.merge(flags_a)
    flags.merge(flags_b)

    op_fn = {
        "add": fp32_add,
        "sub": fp32_sub,
        "mul": fp32_mul,
        "div": fp32_div,
    }.get(operation)
    if op_fn is None:
        raise InvalidConfigurationError(f"Unsupported ALU operation '{operation}'.")

    res_bits, op_flags = op_fn(bits_a, bits_b, mode=rounding_mode, trap_exceptions=trap_exceptions)
    flags.merge(op_flags)

    return {
        "operation": operation,
        "rounding_mode": rounding_mode,
        "operand_a": decode_fp32_bits(bits_a).to_dict(),
        "operand_b": decode_fp32_bits(bits_b).to_dict(),
        "result": decode_fp32_bits(res_bits).to_dict(),
        "flags": asdict(flags),
    }
