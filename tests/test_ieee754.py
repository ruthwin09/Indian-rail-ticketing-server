import numpy as np
import pytest

from simulator.exceptions import (
    FloatingPointDivisionByZeroError,
    FloatingPointInvalidOperationError,
    FloatingPointOverflowError,
    FloatingPointUnderflowError,
)
from simulator.ieee754 import (
    calculate_rail_fare_ieee754,
    decode_fp32_bits,
    evaluate_fp32_alu_op,
    float_to_fp32_bits,
    fp32_add,
    fp32_div,
    fp32_mul,
    fp32_sub,
)


def test_ieee754_bit_level_ops_match_hardware_float32():
    pairs = [(1450.75, 0.05), (35.40, 1885.975), (-120.25, 450.125), (0.1, 0.2)]
    for x, y in pairs:
        a, _ = float_to_fp32_bits(x)
        b, _ = float_to_fp32_bits(y)
        assert decode_fp32_bits(fp32_add(a, b)[0]).value == float(np.float32(x) + np.float32(y))
        assert decode_fp32_bits(fp32_sub(a, b)[0]).value == float(np.float32(x) - np.float32(y))
        assert decode_fp32_bits(fp32_mul(a, b)[0]).value == float(np.float32(x) * np.float32(y))
        assert decode_fp32_bits(fp32_div(a, b)[0]).value == float(np.float32(x) / np.float32(y))


def test_ieee754_rail_fare_and_rounding_modes():
    res = calculate_rail_fare_ieee754(
        base_fare=1450.75,
        train_class="3A",
        passengers=2,
        is_tatkal=True,
        cancellation_hours_before=None,
    )
    assert len(res["rounding_comparison"]) == 4
    total_fp = res["primary"]["components"]["total_fare_fp32"]["value"]
    exact = res["primary"]["exact_decimal"]["total_fare"]
    assert abs(total_fp - exact) < 0.01

    # General ticket cancelled 24h prior -> 75% refund rule
    ref_res = calculate_rail_fare_ieee754(
        base_fare=1000.0,
        train_class="3A",
        passengers=1,
        is_tatkal=False,
        cancellation_hours_before=24.0,
    )
    assert ref_res["primary"]["exact_decimal"]["refund"] == pytest.approx(1050.0 * 0.75)


def test_ieee754_exception_traps():
    with pytest.raises(FloatingPointOverflowError):
        evaluate_fp32_alu_op(3.4e38, 10.0, "mul", trap_exceptions=True)
    with pytest.raises(FloatingPointUnderflowError):
        evaluate_fp32_alu_op(1e-38, 1e6, "div", trap_exceptions=True)
    with pytest.raises(FloatingPointDivisionByZeroError):
        evaluate_fp32_alu_op(100.0, 0.0, "div", trap_exceptions=True)
    with pytest.raises(FloatingPointInvalidOperationError):
        evaluate_fp32_alu_op(0.0, 0.0, "div", trap_exceptions=True)
