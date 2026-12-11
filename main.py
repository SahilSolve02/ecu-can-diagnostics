"""CLI entry point for the software-only ECU & Virtual CAN Diagnostics Simulator.

Note: Runs the simulated ECU transmitter and diagnostic receiver as separate
threads inside a single Python process using python-can's virtual bus.
"""

import argparse
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import can

from communication.can_bus import CANReceiver, CANSender, create_virtual_bus
from communication.dbc_codec import DBCCodec, ENGINE_DATA_ID
from diagnostics.monitor import DiagnosticMonitor
from diagnostics.reporter import SimulationResult, format_report, write_report
from ecu.engine_ecu import SimulatedECU

VALID_SCENARIOS = (
    "normal",
    "overheat",
    "low_oil",
    "rpm_spike",
    "missing_messages",
)

# Educational example trajectories (rpm, coolant_temp_c, oil_pressure_kpa)
SCENARIO_STEPS: Dict[str, List[Tuple[float, float, float]]] = {
    "normal": [
        (850.0, 88.0, 270.0),
        (1200.0, 89.0, 300.0),
        (1800.0, 90.0, 340.0),
        (2200.0, 91.0, 360.0),
        (1500.0, 90.0, 320.0),
    ],
    "overheat": [
        (1800.0, 95.0, 320.0),
        (2100.0, 102.0, 315.0),
        (2300.0, 108.0, 305.0),
        (2400.0, 114.0, 300.0),
        (2200.0, 119.0, 295.0),
    ],
    "low_oil": [
        (1600.0, 90.0, 260.0),
        (1650.0, 91.0, 190.0),
        (1700.0, 92.0, 140.0),
        (1650.0, 92.0, 115.0),
        (1500.0, 93.0, 100.0),
    ],
    "rpm_spike": [
        (1500.0, 90.0, 310.0),
        (3200.0, 92.0, 410.0),
        (5800.0, 95.0, 480.0),
        (6850.0, 97.0, 510.0),
        (7100.0, 98.0, 520.0),
    ],
    "missing_messages": [],
}


def run_scenario(
    scenario: str,
    num_frames: int = 5,
    channel: Optional[str] = None,
    log_file: Optional[Path] = None,
) -> SimulationResult:
    """Execute one threaded virtual-CAN simulation scenario and return results."""
    if scenario not in VALID_SCENARIOS:
        raise ValueError(
            f"Unsupported scenario '{scenario}'. Choose from: {VALID_SCENARIOS}"
        )
    if num_frames < 1:
        raise ValueError("num_frames must be at least 1.")

    vcan_channel = channel or f"vcan_{scenario}_{time.monotonic_ns()}"
    tx_bus = create_virtual_bus(vcan_channel)
    rx_bus = create_virtual_bus(vcan_channel)

    codec = DBCCodec()
    monitor = DiagnosticMonitor(codec=codec, log_file=log_file)
    ecu = SimulatedECU()
    sender = CANSender(tx_bus)
    receiver = CANReceiver(rx_bus)

    stop_event = threading.Event()
    frames_sent = 0

    def handle_received(msg: can.Message) -> None:
        monitor.process_can_frame(msg)

    rx_thread = threading.Thread(
        target=receiver.listen,
        args=(stop_event, handle_received, 0.05),
        daemon=True,
    )
    rx_thread.start()

    try:
        if scenario == "missing_messages":
            wait_s = monitor.thresholds.message_timeout_s + 0.05
            time.sleep(wait_s)
            if monitor.frames_received == 0:
                monitor.record_missing_message(wait_s)
        else:
            steps = SCENARIO_STEPS[scenario]
            for idx in range(num_frames):
                rpm, temp, pressure = steps[idx % len(steps)]
                ecu.update_sensors(
                    rpm=rpm, coolant_temp_c=temp, oil_pressure_kpa=pressure
                )
                snapshot = ecu.read_sensors()
                payload = codec.encode_engine_data(
                    rpm=snapshot["rpm"],
                    coolant_temp_c=snapshot["coolant_temp_c"],
                    oil_pressure_kpa=snapshot["oil_pressure_kpa"],
                    alive_counter=idx,
                )
                sender.send_frame(ENGINE_DATA_ID, payload)
                frames_sent += 1
                time.sleep(0.05)

            # Wait briefly for receiver thread to drain the final frame.
            deadline = time.monotonic() + 1.0
            while (
                monitor.frames_received < frames_sent
                and time.monotonic() < deadline
            ):
                time.sleep(0.01)

        stop_event.set()
        rx_thread.join(timeout=1.0)

        passed = (not monitor.has_faults()) and (monitor.frames_received > 0)
        return SimulationResult(
            scenario=scenario,
            passed=passed,
            frames_sent=frames_sent,
            frames_received=monitor.frames_received,
            invalid_frames=monitor.invalid_frames,
            fault_codes=monitor.get_unique_fault_codes(),
            faults=list(monitor.faults),
            decoded_history=list(monitor.decoded_history),
            log_entries=list(monitor.log_entries),
        )
    finally:
        stop_event.set()
        monitor.close()
        tx_bus.shutdown()
        rx_bus.shutdown()


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description=(
            "Software-only ECU Diagnostics & Virtual CAN Test Simulator "
            "(educational example thresholds and SIM- fault codes)."
        )
    )
    parser.add_argument(
        "--scenario",
        choices=VALID_SCENARIOS,
        default="normal",
        help="Simulation scenario to run (default: normal).",
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=5,
        help="Number of CAN frames to send for active scenarios (default: 5).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to save the formatted simulation report.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any diagnostic fault is detected.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments, execute the scenario, and print the report."""
    parser = build_parser()
    args = parser.parse_args(argv)

    result = run_scenario(scenario=args.scenario, num_frames=args.frames)
    report_text = format_report(result)
    print(report_text)

    if args.output is not None:
        saved_path = write_report(report_text, args.output)
        print(f"\nReport saved to: {saved_path}")

    if args.strict and not result.passed:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
