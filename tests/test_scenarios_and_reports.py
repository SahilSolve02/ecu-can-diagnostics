"""Integration tests for CLI scenarios and diagnostic report output."""

from pathlib import Path

import pytest

from diagnostics.reporter import format_report
from main import main, run_scenario


@pytest.mark.parametrize(
    "scenario,expected_pass,expected_codes",
    [
        ("normal", True, []),
        ("overheat", False, ["SIM-101"]),
        ("low_oil", False, ["SIM-102"]),
        ("rpm_spike", False, ["SIM-103"]),
        ("missing_messages", False, ["SIM-203"]),
    ],
)
def test_simulation_scenarios(
    scenario: str, expected_pass: bool, expected_codes: list
) -> None:
    result = run_scenario(scenario=scenario, num_frames=5)
    assert result.passed is expected_pass
    assert result.fault_codes == expected_codes

    report = format_report(result)
    assert "[1] PASS/FAIL SUMMARY" in report
    assert "[2] SAMPLE SIMULATION OUTPUT" in report
    assert "[3] ERROR REPORT" in report
    assert "[4] DIAGNOSTIC FAULT LOG" in report


def test_cli_writes_report_and_respects_strict_flag(tmp_path: Path) -> None:
    out_file = tmp_path / "cli_report.txt"
    exit_code = main(
        ["--scenario", "overheat", "--frames", "5", "--output", str(out_file)]
    )
    assert exit_code == 0
    assert out_file.is_file()
    content = out_file.read_text(encoding="utf-8")
    assert "SIM-101" in content
    assert "Overall Status  : FAIL" in content

    strict_code = main(["--scenario", "overheat", "--frames", "5", "--strict"])
    assert strict_code == 1
