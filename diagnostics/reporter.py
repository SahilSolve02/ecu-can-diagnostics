"""Report formatting and output helpers for the ECU CAN diagnostics simulator."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Union

from diagnostics.fault_codes import FaultEvent


@dataclass
class SimulationResult:
    """Structured outcome of a single simulated ECU-to-CAN diagnostic run."""

    scenario: str
    passed: bool
    frames_sent: int
    frames_received: int
    invalid_frames: int
    fault_codes: List[str]
    faults: List[FaultEvent]
    decoded_history: List[Dict[str, float]]
    log_entries: List[str]


def format_report(result: SimulationResult) -> str:
    """Build a human-readable PASS/FAIL, error, telemetry, and log report."""
    status = "PASS" if result.passed else "FAIL"
    lines: List[str] = [
        "======================================================================",
        "ECU DIAGNOSTICS & VIRTUAL CAN SIMULATION REPORT",
        "Note: Software-only simulation. Educational thresholds; SIM- codes only.",
        "======================================================================",
        "",
        "[1] PASS/FAIL SUMMARY",
        f"  Scenario        : {result.scenario}",
        f"  Overall Status  : {status}",
        f"  Frames Sent     : {result.frames_sent}",
        f"  Frames Received : {result.frames_received}",
        f"  Invalid Frames  : {result.invalid_frames}",
        f"  Unique SIM Codes: {', '.join(result.fault_codes) if result.fault_codes else 'None'}",
        "",
        "[2] SAMPLE SIMULATION OUTPUT (DECODED CAN TELEMETRY)",
    ]

    if result.decoded_history:
        for idx, frame in enumerate(result.decoded_history, start=1):
            lines.append(
                f"  Frame #{idx}: RPM={frame['EngineRPM']:.1f}, "
                f"CoolantTemp={frame['CoolantTemp']:.1f} degC, "
                f"OilPressure={frame['OilPressure']:.1f} kPa, "
                f"Counter={int(frame['AliveCounter'])}"
            )
    else:
        lines.append("  No valid CAN telemetry frames decoded.")

    lines.extend(["", "[3] ERROR REPORT (DETECTED FAULTS)"])
    if result.faults:
        counts = Counter(fault.code for fault in result.faults)
        for code in sorted(counts):
            sample = next(f for f in result.faults if f.code == code)
            lines.append(
                f"  {code} [{sample.severity}] x{counts[code]} -> {sample.message}"
            )
    else:
        lines.append("  No diagnostic faults detected.")

    lines.extend(["", "[4] DIAGNOSTIC FAULT LOG"])
    if result.log_entries:
        for entry in result.log_entries:
            lines.append(f"  {entry}")
    else:
        lines.append("  (No log entries recorded.)")

    lines.append(
        "======================================================================"
    )
    return "\n".join(lines)


def write_report(report_text: str, output_path: Union[str, Path]) -> Path:
    """Write a formatted diagnostic report to disk and return its path."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report_text + "\n", encoding="utf-8")
    return path
