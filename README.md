# ECU Diagnostics & CAN-Based Test Automation Simulator

![CI](https://github.com/SahilSolve02/ecu-can-diagnostics/actions/workflows/ci.yml/badge.svg)

A software-only Electronic Control Unit (ECU) and virtual CAN diagnostics simulator written in Python. It models engine sensor telemetry (`EngineRPM`, `CoolantTemp`, `OilPressure`), encodes and decodes CAN frames against a DBC database (`dbc/engine.dbc`), detects abnormal conditions with `SIM-` fault codes, and verifies behavior through an automated `pytest` suite.

> **Simulation Scope & Honesty Notice**
> - This project is a **100% software-based simulation** running on a standard laptop. It is **not** physical ECU testing, real vehicle testing, or Hardware-in-the-Loop (HIL) testing.
> - All sensor limits and diagnostic thresholds in `config/thresholds.json` are **educational examples**, not OEM specifications.
> - All fault codes use a **`SIM-`** prefix (e.g., `SIM-101`) so they cannot be confused with real OBD-II or UDS Diagnostic Trouble Codes (DTCs).

---

## How It Works (Background)

### What is an ECU?

A modern car contains many small embedded computers called **Electronic Control Units (ECUs)** that monitor sensors and control subsystems such as the engine, brakes, and transmission. The engine ECU continuously reads values like engine speed (RPM), coolant temperature, and oil pressure.

<img src="docs/images/inside_ecu.jpg" width="600" alt="Inside an Electronic Control Unit circuit board">

*Inside an Electronic Control Unit (ECU). Photo: Snewkirk7953, CC BY-SA 3.0. See [docs/IMAGE_CREDITS.md](docs/IMAGE_CREDITS.md).*

### What is CAN?

**Controller Area Network (CAN)** is a shared two-wire communication bus (`CAN_H` and `CAN_L`) connecting ECUs inside a vehicle so they do not need separate point-to-point wires between every module. Each ECU broadcasts short frames containing a message **ID** and up to **8 bytes of data**, allowing the engine ECU to share values such as RPM and coolant temperature with other systems on the bus.

<img src="docs/images/can_bus_topology.png" width="600" alt="CAN bus topology diagram">

*CAN bus topology diagram showing nodes connected to a two-wire bus (`CAN_H` / `CAN_L`) with termination resistors. Diagram: Taras Babich, CC BY-SA 4.0. See [docs/IMAGE_CREDITS.md](docs/IMAGE_CREDITS.md).*

### Vehicle diagnostics

During servicing or testing, a diagnostic scanner connects to the vehicle's CAN network to request status data and read stored fault information from an ECU when a sensor or system behaves abnormally.

<img src="docs/images/obd_diagnostics.jpg" width="600" alt="OBD Auto Scanner communicating with a vehicle ECU">

*Handheld OBD diagnostic scanner communicating with an ECU. Photo: Adelelfrih, CC BY-SA 3.0. See [docs/IMAGE_CREDITS.md](docs/IMAGE_CREDITS.md).*

> The three images above are real-world reference photos and diagrams from Wikimedia Commons, not output from this project. This project is a software-only simulation. It uses no physical ECU, vehicle, CAN adapter or OBD scanner. SIM- fault codes and thresholds are educational examples, not real OBD-II/UDS codes or OEM values.

### What this project simulates

In this repository, a software-simulated engine ECU sends RPM, coolant temperature, and oil pressure over an in-process virtual CAN bus (`python-can`) using signal definitions from a DBC file (`cantools`), while a diagnostic monitor checks incoming frames for threshold and bus faults and is verified by automated `pytest` tests.

---

## Features

- **Simulated ECU Sensor Model (`ecu/engine_ecu.py`)**: Validates and maintains engine RPM, coolant temperature (°C), and oil pressure (kPa) with atomic updates and range checks.
- **Threaded Virtual CAN Bus (`communication/can_bus.py`)**: Uses `python-can`'s `virtual` interface to run the ECU transmitter and diagnostic receiver in separate threads inside a single Python process.
- **DBC Integration (`dbc/engine.dbc`, `communication/dbc_codec.py`)**: Defines `EngineData` (`0x100`, DLC 6) with signal scaling, offset (`-40` °C for coolant temperature), and strict CAN ID / payload-length validation via `cantools`.
- **Configurable Diagnostic Monitor (`diagnostics/monitor.py`)**: Loads thresholds from `config/thresholds.json`, logs telemetry and faults via Python's `logging` module, and detects sensor faults plus communication errors (unknown CAN IDs, DLC mismatches, message timeouts).
- **Scenario CLI & Reporting (`main.py`, `diagnostics/reporter.py`)**: Injects fault scenarios (`normal`, `overheat`, `low_oil`, `rpm_spike`, `missing_messages`) and produces PASS/FAIL summaries, telemetry logs, and error reports.
- **Automated Testing (`tests/`)**: 50 `pytest` test cases with `pytest-cov` coverage reporting and GitHub Actions CI.

---

## Architecture

```mermaid
flowchart LR
    ECU["SimulatedECU (RPM, Temp, Oil)"] --> Codec["DBCCodec (cantools + engine.dbc)"]
    Codec --> Sender["CANSender (TX Thread)"]
    Sender --> VBus["python-can Virtual Bus (Single Process)"]
    VBus --> Receiver["CANReceiver (RX Thread)"]
    Receiver --> Monitor["DiagnosticMonitor (Thresholds + logging)"]
    Config["config/thresholds.json"] --> Monitor
    Monitor --> Report["Reporter (PASS/FAIL + SIM- Faults)"]
```

---

## Tech Stack

- **Language:** Python 3.12+ (tested on Python 3.14.2)
- **CAN & DBC:** `python-can==4.6.1`, `cantools==45.3.1`
- **Testing & Coverage:** `pytest==9.2.0`, `pytest-cov==7.1.0`
- **Standard Library:** `threading`, `json`, `logging`, `argparse`, `dataclasses`, `pathlib`
- **CI:** GitHub Actions (`.github/workflows/ci.yml`)

---

## Project Structure

```text
ecu-can-diagnostics/
├── .github/workflows/ci.yml     # GitHub Actions pytest workflow
├── communication/
│   ├── can_bus.py               # Virtual CAN sender and receiver
│   └── dbc_codec.py             # DBC encode/decode and ID/DLC checks
├── config/
│   └── thresholds.json          # Educational diagnostic thresholds
├── dbc/
│   └── engine.dbc               # EngineData CAN message & signals
├── diagnostics/
│   ├── fault_codes.py           # SIM- fault definitions and events
│   ├── monitor.py               # Signal evaluation & diagnostic logging
│   └── reporter.py              # PASS/FAIL summary and text formatter
├── docs/
│   ├── images/                  # Reference photos, CAN diagram, and demo screenshots
│   ├── IMAGE_CREDITS.md         # Attribution and licences for Wikimedia Commons images
│   └── design-notes.md          # Personal design notes
├── ecu/
│   └── engine_ecu.py            # SimulatedECU sensor model
├── reports/
│   └── sample_report.txt        # Committed sample overheat report
├── tests/
│   ├── test_can_and_dbc.py      # Virtual CAN and DBC codec tests
│   ├── test_diagnostics.py      # Fault, boundary, and logging tests
│   ├── test_ecu.py              # ECU sensor validation tests
│   └── test_scenarios_and_reports.py
├── main.py                      # Scenario CLI runner
└── requirements.txt             # Pinned Python dependencies
```

---

## Simulation Fault Codes (`SIM-` Prefix)

| Code | Severity | Condition (Educational Example) |
| :--- | :--- | :--- |
| `SIM-101` | CRITICAL | Coolant temperature > `105.0` °C |
| `SIM-102` | CRITICAL | Oil pressure < `150.0` kPa |
| `SIM-103` | WARNING | Engine RPM < `500.0` or > `6500.0` |
| `SIM-201` | ERROR | Unknown / invalid CAN arbitration ID received |
| `SIM-202` | ERROR | Payload length (DLC) mismatch or decode error |
| `SIM-203` | CRITICAL | Missing CAN message (timeout exceeded) |

---

## Installation (Windows PowerShell)

```powershell
git clone https://github.com/SahilSolve02/ecu-can-diagnostics.git
cd ecu-can-diagnostics
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(If PowerShell blocks virtual environment activation, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once and retry.)*

---

## Usage

Run any scenario from the command line:

```powershell
python main.py --scenario normal
python main.py --scenario overheat
python main.py --scenario low_oil
python main.py --scenario rpm_spike
python main.py --scenario missing_messages
```

Optional flags:
- `--frames 10` — number of CAN frames to transmit (default: `5`)
- `--output reports\my_report.txt` — save the report to a file
- `--strict` — exit with status code `1` if any `SIM-` fault is detected

---

## Running Automated Tests

```powershell
pytest --cov=ecu --cov=communication --cov=diagnostics --cov=main --cov-report=term-missing -v
```

Latest local run result: **50 passed in 3.48s**, **83% total coverage**.

---

## Sample Output (`python main.py --scenario overheat`)

```text
======================================================================
ECU DIAGNOSTICS & VIRTUAL CAN SIMULATION REPORT
Note: Software-only simulation. Educational thresholds; SIM- codes only.
======================================================================

[1] PASS/FAIL SUMMARY
  Scenario        : overheat
  Overall Status  : FAIL
  Frames Sent     : 5
  Frames Received : 5
  Invalid Frames  : 0
  Unique SIM Codes: SIM-101

[2] SAMPLE SIMULATION OUTPUT (DECODED CAN TELEMETRY)
  Frame #1: RPM=1800.0, CoolantTemp=95.0 degC, OilPressure=320.0 kPa, Counter=0
  Frame #2: RPM=2100.0, CoolantTemp=102.0 degC, OilPressure=315.0 kPa, Counter=1
  Frame #3: RPM=2300.0, CoolantTemp=108.0 degC, OilPressure=305.0 kPa, Counter=2
  Frame #4: RPM=2400.0, CoolantTemp=114.0 degC, OilPressure=300.0 kPa, Counter=3
  Frame #5: RPM=2200.0, CoolantTemp=119.0 degC, OilPressure=295.0 kPa, Counter=4

[3] ERROR REPORT (DETECTED FAULTS)
  SIM-101 [CRITICAL] x3 -> Coolant temperature 108.0 degC exceeds limit 105.0 degC

[4] DIAGNOSTIC FAULT LOG
  2026-12-11 15:58:57 [INFO] RX 0x100 | RPM=1800.0 | Temp=95.0 degC | Oil=320.0 kPa
  2026-12-11 15:58:57 [INFO] RX 0x100 | RPM=2100.0 | Temp=102.0 degC | Oil=315.0 kPa
  2026-12-11 15:58:57 [INFO] RX 0x100 | RPM=2300.0 | Temp=108.0 degC | Oil=305.0 kPa
  2026-12-11 15:58:57 [CRITICAL] SIM-101 (CRITICAL): Coolant temperature 108.0 degC exceeds limit 105.0 degC
  2026-12-11 15:58:58 [INFO] RX 0x100 | RPM=2400.0 | Temp=114.0 degC | Oil=300.0 kPa
  2026-12-11 15:58:58 [CRITICAL] SIM-101 (CRITICAL): Coolant temperature 114.0 degC exceeds limit 105.0 degC
  2026-12-11 15:58:58 [INFO] RX 0x100 | RPM=2200.0 | Temp=119.0 degC | Oil=295.0 kPa
  2026-12-11 15:58:58 [CRITICAL] SIM-101 (CRITICAL): Coolant temperature 119.0 degC exceeds limit 105.0 degC
======================================================================
```

---

## Demo

### Automated tests

<img src="docs/images/pytest_results.png" width="600" alt="Pytest automated test and coverage output">

*50 tests passing, 83% total coverage (pytest-cov).*

### Overheat scenario

<img src="docs/images/demo_overheat.png" width="600" alt="Overheat scenario CLI output showing SIM-101 fault">

*This scenario injects an engine overheating condition (`python main.py --scenario overheat`). Diagnostics detect coolant temperature above the 105 degC educational limit and raise `SIM-101`, so `Overall Status: FAIL` is the expected result because a fault was detected.*

---

## Limitations & Future Work

- **Single-process virtual bus:** `python-can`'s `virtual` interface connects endpoints only within one Python process. Running ECU and monitor as separate OS processes would require SocketCAN (Linux `vcan0`), a broker/IPC layer, or hardware CAN interfaces.
- **Static sensor trajectories:** Sensor values follow scripted step sequences rather than a closed-loop thermodynamic engine model.
- **Future improvements:** Multi-message DBC arbitration testing, simulated UDS (`0x19` ReadDTCInformation-style) request/response service, and an optional C++ CAN frame decoder extension once Python requirements stabilize.
