"""Simulation-only diagnostic fault code definitions.

IMPORTANT: All fault codes in this module use the 'SIM-' prefix to make clear
they are educational simulation codes and NOT real OBD-II or UDS DTCs.
"""

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class FaultDefinition:
    """Metadata describing a simulation-only fault code."""

    code: str
    severity: str
    description: str


FAULT_DEFINITIONS: Dict[str, FaultDefinition] = {
    "SIM-101": FaultDefinition(
        code="SIM-101",
        severity="CRITICAL",
        description="High coolant temperature above configured threshold",
    ),
    "SIM-102": FaultDefinition(
        code="SIM-102",
        severity="CRITICAL",
        description="Low oil pressure below configured threshold",
    ),
    "SIM-103": FaultDefinition(
        code="SIM-103",
        severity="WARNING",
        description="Abnormal engine RPM outside configured operating range",
    ),
    "SIM-201": FaultDefinition(
        code="SIM-201",
        severity="ERROR",
        description="Invalid or unknown CAN arbitration ID received",
    ),
    "SIM-202": FaultDefinition(
        code="SIM-202",
        severity="ERROR",
        description="Invalid CAN payload length (DLC mismatch) or decode failure",
    ),
    "SIM-203": FaultDefinition(
        code="SIM-203",
        severity="CRITICAL",
        description="Missing CAN message: expected frame not received before timeout",
    ),
}


@dataclass(frozen=True)
class FaultEvent:
    """Represents one detected diagnostic fault instance during a run."""

    code: str
    severity: str
    message: str
    timestamp_s: float
