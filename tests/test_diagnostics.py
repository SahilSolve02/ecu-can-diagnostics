"""Tests for diagnostic fault detection, thresholds, boundaries, and logging."""

import json
from pathlib import Path

import can
import pytest

from communication.can_bus import CANReceiver, create_virtual_bus
from communication.dbc_codec import ENGINE_DATA_ID
from diagnostics.monitor import DiagnosticMonitor, load_thresholds


def _make_engine_frame(
    monitor: DiagnosticMonitor,
    rpm: float,
    temp: float,
    pressure: float,
    counter: int = 1,
) -> can.Message:
    payload = monitor.codec.encode_engine_data(rpm, temp, pressure, counter)
    return can.Message(
        arbitration_id=ENGINE_DATA_ID, data=payload, is_extended_id=False
    )


def test_normal_readings_produce_no_faults() -> None:
    monitor = DiagnosticMonitor()
    try:
        frame = _make_engine_frame(monitor, rpm=1500.0, temp=90.0, pressure=300.0)
        decoded = monitor.process_can_frame(frame)
        assert decoded is not None
        assert not monitor.has_faults()
        assert monitor.get_unique_fault_codes() == []
    finally:
        monitor.close()


def test_high_coolant_temperature_triggers_sim_101() -> None:
    monitor = DiagnosticMonitor()
    try:
        frame = _make_engine_frame(monitor, rpm=2000.0, temp=115.0, pressure=300.0)
        monitor.process_can_frame(frame)
        assert monitor.get_unique_fault_codes() == ["SIM-101"]
    finally:
        monitor.close()


def test_low_oil_pressure_triggers_sim_102() -> None:
    monitor = DiagnosticMonitor()
    try:
        frame = _make_engine_frame(monitor, rpm=2000.0, temp=90.0, pressure=110.0)
        monitor.process_can_frame(frame)
        assert monitor.get_unique_fault_codes() == ["SIM-102"]
    finally:
        monitor.close()


@pytest.mark.parametrize("abnormal_rpm", [300.0, 7200.0])
def test_abnormal_rpm_triggers_sim_103(abnormal_rpm: float) -> None:
    monitor = DiagnosticMonitor()
    try:
        frame = _make_engine_frame(
            monitor, rpm=abnormal_rpm, temp=90.0, pressure=300.0
        )
        monitor.process_can_frame(frame)
        assert monitor.get_unique_fault_codes() == ["SIM-103"]
    finally:
        monitor.close()


@pytest.mark.parametrize(
    "rpm,temp,pressure,expected_codes",
    [
        # Exact passing boundaries (per config/thresholds.json)
        (500.0, 105.0, 150.0, []),
        (6500.0, 105.0, 150.0, []),
        # Just past each boundary
        (499.75, 105.0, 150.0, ["SIM-103"]),
        (6500.25, 105.0, 150.0, ["SIM-103"]),
        (1000.0, 106.0, 150.0, ["SIM-101"]),
        (1000.0, 105.0, 149.9, ["SIM-102"]),
    ],
)
def test_threshold_boundary_conditions(
    rpm: float, temp: float, pressure: float, expected_codes: list
) -> None:
    monitor = DiagnosticMonitor()
    try:
        frame = _make_engine_frame(monitor, rpm=rpm, temp=temp, pressure=pressure)
        monitor.process_can_frame(frame)
        assert monitor.get_unique_fault_codes() == expected_codes
    finally:
        monitor.close()


def test_invalid_can_id_triggers_sim_201() -> None:
    monitor = DiagnosticMonitor()
    try:
        bad_frame = can.Message(
            arbitration_id=0x777, data=b"\x01\x02\x03\x04\x05\x06", is_extended_id=False
        )
        decoded = monitor.process_can_frame(bad_frame)
        assert decoded is None
        assert monitor.invalid_frames == 1
        assert monitor.get_unique_fault_codes() == ["SIM-201"]
    finally:
        monitor.close()


def test_wrong_payload_length_triggers_sim_202() -> None:
    monitor = DiagnosticMonitor()
    try:
        short_frame = can.Message(
            arbitration_id=ENGINE_DATA_ID, data=b"\x01\x02", is_extended_id=False
        )
        decoded = monitor.process_can_frame(short_frame)
        assert decoded is None
        assert monitor.invalid_frames == 1
        assert monitor.get_unique_fault_codes() == ["SIM-202"]
    finally:
        monitor.close()


def test_missing_can_message_timeout_triggers_sim_203() -> None:
    rx_bus = create_virtual_bus("test_missing_msg")
    monitor = DiagnosticMonitor()
    try:
        receiver = CANReceiver(rx_bus)
        msg = receiver.receive_frame(timeout_s=0.05)
        assert msg is None
        monitor.record_missing_message(elapsed_s=0.6)
        assert monitor.get_unique_fault_codes() == ["SIM-203"]
    finally:
        monitor.close()
        rx_bus.shutdown()


def test_diagnostic_logging_writes_entries_and_file(tmp_path: Path) -> None:
    log_path = tmp_path / "diagnostic.log"
    monitor = DiagnosticMonitor(log_file=log_path)
    try:
        frame = _make_engine_frame(monitor, rpm=2000.0, temp=120.0, pressure=300.0)
        monitor.process_can_frame(frame)
        assert len(monitor.log_entries) >= 2
        assert any("SIM-101" in entry for entry in monitor.log_entries)
    finally:
        monitor.close()

    file_text = log_path.read_text(encoding="utf-8")
    assert "SIM-101" in file_text
    assert "RX 0x100" in file_text


def test_load_thresholds_rejects_invalid_config(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad_thresholds.json"
    bad_cfg.write_text(
        json.dumps(
            {
                "min_rpm": 5000.0,
                "max_rpm": 1000.0,
                "max_coolant_temp_c": 105.0,
                "min_oil_pressure_kpa": 150.0,
                "message_timeout_s": 0.5,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        load_thresholds(bad_cfg)
