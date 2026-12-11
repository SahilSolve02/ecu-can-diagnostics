"""Diagnostic monitor for decoded CAN signals and bus errors.

Note: This is a software-only simulation. Thresholds loaded from JSON are
educational examples, and all fault codes use the 'SIM-' prefix.
"""

import json
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Union

import can

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from communication.dbc_codec import (
    DBCCodec,
    InvalidPayloadLengthError,
    UnknownCANIDError,
)
from diagnostics.fault_codes import FAULT_DEFINITIONS, FaultEvent

DEFAULT_THRESHOLDS_PATH = PROJECT_ROOT / "config" / "thresholds.json"


@dataclass(frozen=True)
class DiagnosticThresholds:
    """Validated diagnostic threshold configuration."""

    min_rpm: float
    max_rpm: float
    max_coolant_temp_c: float
    min_oil_pressure_kpa: float
    message_timeout_s: float


def load_thresholds(
    config_path: Union[str, Path] = DEFAULT_THRESHOLDS_PATH,
) -> DiagnosticThresholds:
    """Load and validate diagnostic thresholds from a JSON file."""
    path = Path(config_path)
    if not path.is_file():
        raise FileNotFoundError(f"Thresholds config not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    required_keys = (
        "min_rpm",
        "max_rpm",
        "max_coolant_temp_c",
        "min_oil_pressure_kpa",
        "message_timeout_s",
    )
    for key in required_keys:
        if key not in raw:
            raise KeyError(f"Missing required threshold key: {key}")
        val = raw[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise TypeError(f"Threshold '{key}' must be numeric, got {type(val).__name__}")

    thresholds = DiagnosticThresholds(
        min_rpm=float(raw["min_rpm"]),
        max_rpm=float(raw["max_rpm"]),
        max_coolant_temp_c=float(raw["max_coolant_temp_c"]),
        min_oil_pressure_kpa=float(raw["min_oil_pressure_kpa"]),
        message_timeout_s=float(raw["message_timeout_s"]),
    )
    if thresholds.min_rpm >= thresholds.max_rpm:
        raise ValueError("min_rpm must be strictly less than max_rpm.")
    if thresholds.message_timeout_s <= 0:
        raise ValueError("message_timeout_s must be positive.")
    return thresholds


class _ListLogHandler(logging.Handler):
    """Collects formatted log lines in memory for test inspection and reports."""

    def __init__(self, target: List[str]) -> None:
        super().__init__()
        self._target = target

    def emit(self, record: logging.LogRecord) -> None:
        self._target.append(self.format(record))


class DiagnosticMonitor:
    """Evaluates CAN frames and sensor signals against configured thresholds."""

    def __init__(
        self,
        codec: Optional[DBCCodec] = None,
        thresholds: Optional[DiagnosticThresholds] = None,
        log_file: Optional[Union[str, Path]] = None,
    ) -> None:
        self.codec = codec if codec is not None else DBCCodec()
        self.thresholds = (
            thresholds if thresholds is not None else load_thresholds()
        )
        self.faults: List[FaultEvent] = []
        self.log_entries: List[str] = []
        self.decoded_history: List[Dict[str, float]] = []
        self.frames_received: int = 0
        self.invalid_frames: int = 0
        self.last_valid_frame_time: Optional[float] = None

        self.logger = self._configure_logger(log_file)

    def _configure_logger(
        self, log_file: Optional[Union[str, Path]]
    ) -> logging.Logger:
        """Create an isolated logger for this DiagnosticMonitor instance."""
        logger = logging.getLogger(f"ecu_diagnostics.{id(self)}")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logger.handlers.clear()

        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        list_handler = _ListLogHandler(self.log_entries)
        list_handler.setFormatter(formatter)
        logger.addHandler(list_handler)

        if log_file is not None:
            log_path = Path(log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_path, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        return logger

    def _record_fault(self, code: str, detail: str) -> FaultEvent:
        """Record a SIM- fault event and emit a structured log entry."""
        definition = FAULT_DEFINITIONS[code]
        event = FaultEvent(
            code=code,
            severity=definition.severity,
            message=detail,
            timestamp_s=time.time(),
        )
        self.faults.append(event)
        log_level = (
            logging.CRITICAL if definition.severity == "CRITICAL" else logging.ERROR
        )
        self.logger.log(log_level, "%s (%s): %s", code, definition.severity, detail)
        return event

    def evaluate_signals(self, signals: Dict[str, float]) -> List[FaultEvent]:
        """Check decoded engine signals against educational threshold limits."""
        new_faults: List[FaultEvent] = []

        coolant_temp = signals["CoolantTemp"]
        if coolant_temp > self.thresholds.max_coolant_temp_c:
            new_faults.append(
                self._record_fault(
                    "SIM-101",
                    f"Coolant temperature {coolant_temp:.1f} degC exceeds "
                    f"limit {self.thresholds.max_coolant_temp_c:.1f} degC",
                )
            )

        oil_pressure = signals["OilPressure"]
        if oil_pressure < self.thresholds.min_oil_pressure_kpa:
            new_faults.append(
                self._record_fault(
                    "SIM-102",
                    f"Oil pressure {oil_pressure:.1f} kPa below "
                    f"limit {self.thresholds.min_oil_pressure_kpa:.1f} kPa",
                )
            )

        rpm = signals["EngineRPM"]
        if rpm < self.thresholds.min_rpm or rpm > self.thresholds.max_rpm:
            new_faults.append(
                self._record_fault(
                    "SIM-103",
                    f"Engine RPM {rpm:.1f} outside normal range "
                    f"[{self.thresholds.min_rpm:.1f}, {self.thresholds.max_rpm:.1f}]",
                )
            )

        return new_faults

    def process_can_frame(self, msg: can.Message) -> Optional[Dict[str, float]]:
        """Decode an incoming CAN message and check for communication or sensor faults."""
        try:
            signals = self.codec.decode_frame(msg.arbitration_id, bytes(msg.data))
        except UnknownCANIDError as err:
            self.invalid_frames += 1
            self._record_fault("SIM-201", str(err))
            return None
        except (InvalidPayloadLengthError, ValueError) as err:
            self.invalid_frames += 1
            self._record_fault("SIM-202", str(err))
            return None

        self.frames_received += 1
        self.last_valid_frame_time = time.monotonic()
        self.decoded_history.append(signals)
        self.logger.info(
            "RX 0x%03X | RPM=%.1f | Temp=%.1f degC | Oil=%.1f kPa",
            msg.arbitration_id,
            signals["EngineRPM"],
            signals["CoolantTemp"],
            signals["OilPressure"],
        )
        self.evaluate_signals(signals)
        return signals

    def record_missing_message(self, elapsed_s: float) -> FaultEvent:
        """Record a SIM-203 fault when no CAN message arrives within timeout."""
        return self._record_fault(
            "SIM-203",
            f"No valid CAN message received for {elapsed_s:.2f}s "
            f"(timeout {self.thresholds.message_timeout_s:.2f}s)",
        )

    def has_faults(self) -> bool:
        """Return True if any diagnostic fault has been recorded."""
        return len(self.faults) > 0

    def get_unique_fault_codes(self) -> List[str]:
        """Return sorted unique SIM- fault codes recorded in this session."""
        return sorted({fault.code for fault in self.faults})

    def close(self) -> None:
        """Close attached logging handlers (important for Windows file locks)."""
        for handler in list(self.logger.handlers):
            handler.close()
            self.logger.removeHandler(handler)


if __name__ == "__main__":
    print("--- Software-Only Diagnostic Monitor Demo (Stage 4) ---")
    monitor = DiagnosticMonitor()
    try:
        normal_payload = monitor.codec.encode_engine_data(1800.0, 90.0, 320.0, 1)
        monitor.process_can_frame(
            can.Message(arbitration_id=0x100, data=normal_payload, is_extended_id=False)
        )
        overheat_payload = monitor.codec.encode_engine_data(2200.0, 118.0, 310.0, 2)
        monitor.process_can_frame(
            can.Message(arbitration_id=0x100, data=overheat_payload, is_extended_id=False)
        )
        monitor.process_can_frame(
            can.Message(arbitration_id=0x999, data=b"\x01\x02", is_extended_id=False)
        )
        print("Detected unique fault codes:", monitor.get_unique_fault_codes())
        for line in monitor.log_entries:
            print(" ", line)
    finally:
        monitor.close()
