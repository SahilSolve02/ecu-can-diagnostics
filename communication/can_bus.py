"""Virtual CAN bus sender and receiver for software-only ECU simulation.

Uses python-can's 'virtual' interface, which connects Bus instances inside
a single Python process. The ECU transmitter and diagnostic receiver run in
separate threads sharing the same virtual channel name.
"""

import logging
import threading
import time
from typing import Callable, List, Optional

import can

logger = logging.getLogger(__name__)

MAX_CLASSIC_CAN_DLC = 8
MAX_STANDARD_CAN_ID = 0x7FF


def create_virtual_bus(
    channel: str = "vcan0", receive_own_messages: bool = False
) -> can.BusABC:
    """Create a python-can virtual bus endpoint in the current process."""
    if not channel or not channel.strip():
        raise ValueError("Virtual CAN channel name must not be empty.")
    return can.Bus(
        interface="virtual",
        channel=channel,
        receive_own_messages=receive_own_messages,
    )


class CANSender:
    """Transmits CAN frames onto a python-can bus."""

    def __init__(self, bus: can.BusABC) -> None:
        """Initialize the sender with an open python-can Bus."""
        self.bus = bus

    def send_frame(
        self,
        arbitration_id: int,
        data: bytes,
        is_extended_id: bool = False,
    ) -> can.Message:
        """Validate and transmit a classic CAN frame onto the virtual bus."""
        if not is_extended_id and not (0 <= arbitration_id <= MAX_STANDARD_CAN_ID):
            raise ValueError(
                f"Standard CAN ID must be in [0x000, 0x7FF], got {hex(arbitration_id)}"
            )
        if len(data) > MAX_CLASSIC_CAN_DLC:
            raise ValueError(
                f"Classic CAN payload length cannot exceed {MAX_CLASSIC_CAN_DLC} bytes, "
                f"got {len(data)}"
            )

        message = can.Message(
            arbitration_id=arbitration_id,
            data=data,
            is_extended_id=is_extended_id,
        )
        self.bus.send(message)
        return message


class CANReceiver:
    """Receives CAN frames from a python-can bus."""

    def __init__(self, bus: can.BusABC) -> None:
        """Initialize the receiver with an open python-can Bus."""
        self.bus = bus

    def receive_frame(self, timeout_s: float = 0.5) -> Optional[can.Message]:
        """Wait up to timeout_s seconds for a single CAN message."""
        if timeout_s < 0:
            raise ValueError("timeout_s must be non-negative.")
        return self.bus.recv(timeout=timeout_s)

    def listen(
        self,
        stop_event: threading.Event,
        on_message: Callable[[can.Message], None],
        poll_timeout_s: float = 0.1,
    ) -> None:
        """Continuously poll for CAN messages until stop_event is set."""
        while not stop_event.is_set():
            msg = self.receive_frame(timeout_s=poll_timeout_s)
            if msg is not None:
                on_message(msg)


def run_stage2_demo() -> List[can.Message]:
    """Demonstrate threaded virtual CAN transmit and receive in one process."""
    channel_name = "stage2_vcan"
    tx_bus = create_virtual_bus(channel_name)
    rx_bus = create_virtual_bus(channel_name)

    sender = CANSender(tx_bus)
    receiver = CANReceiver(rx_bus)
    received: List[can.Message] = []
    stop_event = threading.Event()

    def handle_frame(msg: can.Message) -> None:
        received.append(msg)

    rx_thread = threading.Thread(
        target=receiver.listen,
        args=(stop_event, handle_frame, 0.05),
        daemon=True,
    )
    rx_thread.start()

    try:
        sample_frames = [
            (0x100, bytes([0x48, 0x0D, 0x82, 0xF0, 0x0A, 0x00])),
            (0x100, bytes([0x70, 0x17, 0x84, 0x2C, 0x0E, 0x00])),
            (0x100, bytes([0x98, 0x21, 0x86, 0x68, 0x12, 0x00])),
        ]
        for arb_id, payload in sample_frames:
            sender.send_frame(arb_id, payload)
            time.sleep(0.05)

        time.sleep(0.15)
        stop_event.set()
        rx_thread.join(timeout=1.0)
    finally:
        tx_bus.shutdown()
        rx_bus.shutdown()

    return received


if __name__ == "__main__":
    print("--- Software-Only Virtual CAN Demo (Stage 2) ---")
    frames = run_stage2_demo()
    print(f"Frames received over virtual CAN: {len(frames)}")
    for idx, frame in enumerate(frames, start=1):
        print(
            f"  [{idx}] ID=0x{frame.arbitration_id:03X} "
            f"DLC={frame.dlc} DATA={frame.data.hex(' ').upper()}"
        )
