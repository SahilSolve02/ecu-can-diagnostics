"""Software-only simulated Engine Control Unit (ECU) sensor model.

Note: This is a software simulation for learning and testing. All sensor
ranges and default values are educational examples, not OEM specifications.
"""

import math
from typing import Dict, Optional


class SimulatedECU:
    """Simulates basic engine sensors with input validation.

    Attributes:
        rpm: Engine speed in revolutions per minute.
        coolant_temp_c: Engine coolant temperature in degrees Celsius.
        oil_pressure_kpa: Engine oil pressure in kilopascals (kPa).
    """

    MIN_RPM: float = 0.0
    MAX_RPM: float = 8000.0
    MIN_COOLANT_TEMP_C: float = -40.0
    MAX_COOLANT_TEMP_C: float = 150.0
    MIN_OIL_PRESSURE_KPA: float = 0.0
    MAX_OIL_PRESSURE_KPA: float = 700.0

    def __init__(
        self,
        rpm: float = 850.0,
        coolant_temp_c: float = 90.0,
        oil_pressure_kpa: float = 280.0,
    ) -> None:
        """Initialize the simulated ECU with realistic warm-idle defaults."""
        self.rpm: float = self._validate_sensor(
            "rpm", rpm, self.MIN_RPM, self.MAX_RPM
        )
        self.coolant_temp_c: float = self._validate_sensor(
            "coolant_temp_c",
            coolant_temp_c,
            self.MIN_COOLANT_TEMP_C,
            self.MAX_COOLANT_TEMP_C,
        )
        self.oil_pressure_kpa: float = self._validate_sensor(
            "oil_pressure_kpa",
            oil_pressure_kpa,
            self.MIN_OIL_PRESSURE_KPA,
            self.MAX_OIL_PRESSURE_KPA,
        )

    @staticmethod
    def _validate_sensor(
        name: str, value: float, min_val: float, max_val: float
    ) -> float:
        """Validate that a sensor reading is a finite number within range."""
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(
                f"{name} must be a number (int or float), got {type(value).__name__}"
            )
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ValueError(f"{name} must be a finite number, got {value}")
        if not (min_val <= numeric_value <= max_val):
            raise ValueError(
                f"{name} value {numeric_value} is out of range "
                f"[{min_val}, {max_val}]"
            )
        return numeric_value

    def update_sensors(
        self,
        rpm: Optional[float] = None,
        coolant_temp_c: Optional[float] = None,
        oil_pressure_kpa: Optional[float] = None,
    ) -> None:
        """Update one or more sensor values after validating all inputs."""
        new_rpm = (
            self.rpm
            if rpm is None
            else self._validate_sensor("rpm", rpm, self.MIN_RPM, self.MAX_RPM)
        )
        new_temp = (
            self.coolant_temp_c
            if coolant_temp_c is None
            else self._validate_sensor(
                "coolant_temp_c",
                coolant_temp_c,
                self.MIN_COOLANT_TEMP_C,
                self.MAX_COOLANT_TEMP_C,
            )
        )
        new_pressure = (
            self.oil_pressure_kpa
            if oil_pressure_kpa is None
            else self._validate_sensor(
                "oil_pressure_kpa",
                oil_pressure_kpa,
                self.MIN_OIL_PRESSURE_KPA,
                self.MAX_OIL_PRESSURE_KPA,
            )
        )
        # Assign only after all inputs pass validation (atomic update).
        self.rpm = new_rpm
        self.coolant_temp_c = new_temp
        self.oil_pressure_kpa = new_pressure

    def read_sensors(self) -> Dict[str, float]:
        """Return a snapshot of the current simulated sensor values."""
        return {
            "rpm": self.rpm,
            "coolant_temp_c": self.coolant_temp_c,
            "oil_pressure_kpa": self.oil_pressure_kpa,
        }


if __name__ == "__main__":
    print("--- Software-Only ECU Simulation (Stage 1) ---")
    ecu = SimulatedECU()
    print("Initial idle state:", ecu.read_sensors())

    ecu.update_sensors(rpm=2500.0, coolant_temp_c=92.0, oil_pressure_kpa=380.0)
    print("Highway cruise state:", ecu.read_sensors())

    try:
        ecu.update_sensors(rpm=-500.0)
    except ValueError as err:
        print("Caught expected validation error:", err)
