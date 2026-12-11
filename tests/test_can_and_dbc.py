"""Tests for virtual CAN communication and DBC encoding/decoding."""

import threading
import time

import can
import pytest

from communication.can_bus import (
    CANReceiver,
    CANSender,
    create_virtual_bus,
)
from communication.dbc_codec import (
    DBCCodec,
    ENGINE_DATA_ID,
    InvalidPayloadLengthError,
    UnknownCANIDError,
)


@pytest.mark.parametrize(
    "rpm,temp,pressure,counter",
    [
        (0.0, -40.0, 0.0, 0),
        (850.0, 90.0, 280.0, 1),
        (2500.0, 92.0, 380.0, 42),
        (8000.0, 150.0, 700.0, 255),
    ],
)
def test_dbc_valid_encode_decode_roundtrip(
    rpm: float, temp: float, pressure: float, counter: int
) -> None:
    codec = DBCCodec()
    payload = codec.encode_engine_data(rpm, temp, pressure, counter)
    assert len(payload) == 6

    decoded = codec.decode_frame(ENGINE_DATA_ID, payload)
    assert decoded["EngineRPM"] == pytest.approx(rpm, abs=0.25)
    assert decoded["CoolantTemp"] == pytest.approx(temp, abs=1.0)
    assert decoded["OilPressure"] == pytest.approx(pressure, abs=0.1)
    assert decoded["AliveCounter"] == float(counter)


def test_dbc_decode_rejects_invalid_can_id() -> None:
    codec = DBCCodec()
    payload = codec.encode_engine_data(850.0, 90.0, 280.0, 0)
    with pytest.raises(UnknownCANIDError):
        codec.decode_frame(0x999, payload)


@pytest.mark.parametrize(
    "bad_payload",
    [b"", b"\x01\x02", b"\x01\x02\x03\x04\x05", b"\x01\x02\x03\x04\x05\x06\x07\x08"],
)
def test_dbc_decode_rejects_wrong_payload_length(bad_payload: bytes) -> None:
    codec = DBCCodec()
    with pytest.raises(InvalidPayloadLengthError):
        codec.decode_frame(ENGINE_DATA_ID, bad_payload)


def test_can_sender_validates_id_and_dlc() -> None:
    bus = create_virtual_bus("test_sender_validation")
    try:
        sender = CANSender(bus)
        with pytest.raises(ValueError):
            sender.send_frame(0x800, b"\x00")
        with pytest.raises(ValueError):
            sender.send_frame(0x100, b"\x00" * 9)
    finally:
        bus.shutdown()


def test_virtual_can_threaded_transmit_and_receive() -> None:
    channel = "test_threaded_vcan"
    tx_bus = create_virtual_bus(channel)
    rx_bus = create_virtual_bus(channel)
    codec = DBCCodec()

    sender = CANSender(tx_bus)
    receiver = CANReceiver(rx_bus)
    received_frames = []
    stop_event = threading.Event()

    rx_thread = threading.Thread(
        target=receiver.listen,
        args=(stop_event, received_frames.append, 0.02),
        daemon=True,
    )
    rx_thread.start()

    try:
        payload = codec.encode_engine_data(1950.0, 91.0, 340.0, 7)
        sender.send_frame(ENGINE_DATA_ID, payload)
        deadline = time.monotonic() + 1.0
        while not received_frames and time.monotonic() < deadline:
            time.sleep(0.01)
    finally:
        stop_event.set()
        rx_thread.join(timeout=1.0)
        tx_bus.shutdown()
        rx_bus.shutdown()

    assert len(received_frames) == 1
    assert isinstance(received_frames[0], can.Message)
    decoded = codec.decode_frame(
        received_frames[0].arbitration_id, bytes(received_frames[0].data)
    )
    assert decoded["EngineRPM"] == pytest.approx(1950.0)
    assert decoded["CoolantTemp"] == pytest.approx(91.0)
    assert decoded["OilPressure"] == pytest.approx(340.0)
