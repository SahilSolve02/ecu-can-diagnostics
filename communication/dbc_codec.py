"""DBC message encoding and decoding using cantools."""

from pathlib import Path
from typing import Dict, Union

import cantools

ENGINE_DATA_ID = 0x100
DEFAULT_DBC_PATH = Path(__file__).resolve().parent.parent / "dbc" / "engine.dbc"


class UnknownCANIDError(KeyError):
    """Raised when a CAN arbitration ID is not defined in the loaded DBC."""

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


class InvalidPayloadLengthError(ValueError):
    """Raised when a CAN payload length does not match the DBC DLC."""


class DBCCodec:
    """Encodes and decodes simulated ECU CAN messages using a DBC file."""

    def __init__(self, dbc_path: Union[str, Path] = DEFAULT_DBC_PATH) -> None:
        """Load the DBC database from disk."""
        resolved_path = Path(dbc_path)
        if not resolved_path.is_file():
            raise FileNotFoundError(f"DBC file not found: {resolved_path}")
        self.dbc_path = resolved_path
        self.database = cantools.database.load_file(str(resolved_path))

    def encode_engine_data(
        self,
        rpm: float,
        coolant_temp_c: float,
        oil_pressure_kpa: float,
        alive_counter: int = 0,
    ) -> bytes:
        """Encode engine sensor readings into a 6-byte EngineData CAN payload."""
        message = self.database.get_message_by_frame_id(ENGINE_DATA_ID)
        signals = {
            "EngineRPM": rpm,
            "CoolantTemp": coolant_temp_c,
            "OilPressure": oil_pressure_kpa,
            "AliveCounter": alive_counter % 256,
        }
        return message.encode(signals)

    def decode_frame(
        self, arbitration_id: int, data: bytes
    ) -> Dict[str, float]:
        """Decode a CAN frame after verifying its CAN ID and payload DLC."""
        try:
            message = self.database.get_message_by_frame_id(arbitration_id)
        except KeyError as exc:
            raise UnknownCANIDError(
                f"Unknown CAN ID: 0x{arbitration_id:03X}"
            ) from exc

        if len(data) != message.length:
            raise InvalidPayloadLengthError(
                f"Invalid payload length for 0x{arbitration_id:03X} "
                f"({message.name}): expected {message.length} bytes, got {len(data)}"
            )

        decoded = message.decode(data, decode_choices=False)
        return {name: float(val) for name, val in decoded.items()}


if __name__ == "__main__":
    print("--- Software-Only DBC Codec Demo (Stage 3) ---")
    codec = DBCCodec()
    payload = codec.encode_engine_data(
        rpm=2500.0,
        coolant_temp_c=92.0,
        oil_pressure_kpa=380.0,
        alive_counter=1,
    )
    print(f"Encoded 0x{ENGINE_DATA_ID:03X} ({len(payload)} bytes): {payload.hex(' ').upper()}")
    decoded_signals = codec.decode_frame(ENGINE_DATA_ID, payload)
    print("Decoded signals:", decoded_signals)
