"""Unit tests for the software-only SimulatedECU sensor model."""

import math
import pytest

from ecu.engine_ecu import SimulatedECU


def test_default_ecu_initialization() -> None:
    ecu = SimulatedECU()
    assert ecu.read_sensors() == {
        "rpm": 850.0,
        "coolant_temp_c": 90.0,
        "oil_pressure_kpa": 280.0,
    }


@pytest.mark.parametrize(
    "rpm,temp,pressure",
    [
        (0.0, -40.0, 0.0),
        (8000.0, 150.0, 700.0),
        (850, 90, 280),
    ],
)
def test_ecu_accepts_valid_boundary_and_int_readings(
    rpm: float, temp: float, pressure: float
) -> None:
    ecu = SimulatedECU(rpm=rpm, coolant_temp_c=temp, oil_pressure_kpa=pressure)
    snapshot = ecu.read_sensors()
    assert snapshot["rpm"] == float(rpm)
    assert snapshot["coolant_temp_c"] == float(temp)
    assert snapshot["oil_pressure_kpa"] == float(pressure)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"rpm": -0.1},
        {"rpm": 8000.1},
        {"coolant_temp_c": -40.1},
        {"coolant_temp_c": 150.1},
        {"oil_pressure_kpa": -1.0},
        {"oil_pressure_kpa": 700.1},
        {"rpm": math.nan},
        {"coolant_temp_c": math.inf},
    ],
)
def test_ecu_rejects_out_of_range_or_non_finite_values(kwargs: dict) -> None:
    ecu = SimulatedECU()
    with pytest.raises(ValueError):
        ecu.update_sensors(**kwargs)


@pytest.mark.parametrize(
    "bad_value",
    [True, False, "1000", None],
)
def test_ecu_rejects_non_numeric_and_boolean_values(bad_value: object) -> None:
    with pytest.raises(TypeError):
        SimulatedECU(rpm=bad_value)  # type: ignore[arg-type]


def test_update_sensors_is_atomic_on_validation_failure() -> None:
    ecu = SimulatedECU(rpm=1200.0, coolant_temp_c=88.0, oil_pressure_kpa=300.0)
    with pytest.raises(ValueError):
        ecu.update_sensors(rpm=3500.0, coolant_temp_c=999.0)
    # Valid rpm must NOT be applied because coolant_temp_c failed validation.
    assert ecu.read_sensors() == {
        "rpm": 1200.0,
        "coolant_temp_c": 88.0,
        "oil_pressure_kpa": 300.0,
    }
