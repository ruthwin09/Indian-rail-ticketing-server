"""Custom exceptions for the Indian Rail Ticketing COA Memory Subsystem Simulator."""


class SimulatorError(Exception):
    """Base exception for all simulator errors."""

    def __init__(self, message: str, code: str = "SIMULATOR_ERROR", details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}

    def to_dict(self) -> dict:
        return {
            "error": self.code,
            "message": self.message,
            "details": self.details,
        }


class InvalidConfigurationError(SimulatorError):
    """Raised when cache, VM, workload, I/O, or core parameters are invalid."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, code="INVALID_CONFIGURATION", details=details)


class InvalidAddressError(SimulatorError):
    """Raised when a virtual or physical memory address is out of bounds or misaligned."""

    def __init__(self, message: str, address: int | None = None, details: dict | None = None):
        merged = {"address": hex(address) if address is not None else None}
        if details:
            merged.update(details)
        super().__init__(message, code="INVALID_ADDRESS", details=merged)


class FloatingPointException(SimulatorError):
    """Base exception for IEEE 754 floating-point arithmetic anomalies."""


class FloatingPointOverflowError(FloatingPointException):
    """Raised when an IEEE 754 single-precision operation exceeds max finite magnitude."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, code="FP_OVERFLOW", details=details)


class FloatingPointUnderflowError(FloatingPointException):
    """Raised when an IEEE 754 single-precision operation underflows below min normal/subnormal."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, code="FP_UNDERFLOW", details=details)


class FloatingPointDivisionByZeroError(FloatingPointException):
    """Raised on IEEE 754 division by zero when strict exception trapping is enabled."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, code="FP_DIV_ZERO", details=details)


class FloatingPointInvalidOperationError(FloatingPointException):
    """Raised on invalid IEEE 754 operations (e.g. 0/0, Inf - Inf, NaN input)."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message, code="FP_INVALID_OP", details=details)
