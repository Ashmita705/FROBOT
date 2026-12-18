import serial
import time
import threading


class ArduinoInterface:

    def __init__(self, port="/dev/ttyUSB0"):
        self.port = port
        self.connection = None
        self.lock = threading.Lock()
        self.rx_buffer = bytearray()

    def connect(self):
        self.connection = serial.Serial(
            self.port,
            115200,
            timeout=0.1,
            write_timeout=0.2
        )

        # Arduino may reset when serial opens.
        time.sleep(3)

        self.send("S")
        print("[ARDUINO] Connected. Remaining stopped.")

    def send(self, command):
        with self.lock:
            if self.connection is None:
                raise RuntimeError("Arduino not connected")

            self.connection.write(
                (command + "\n").encode()
            )

    def heartbeat(self):
        self.send("H")

    def emergency_stop(self):
        self.send("E")

    def reset_emergency(self):
        self.send("C")

    def stop(self):
        self.send("S")

    def read_messages(self):
        messages = []

        with self.lock:
            if self.connection is not None:
                available = self.connection.in_waiting

                if available:
                    self.rx_buffer.extend(
                        self.connection.read(min(available, 4096))
                    )

                while b"\n" in self.rx_buffer:
                    line, _, remaining = self.rx_buffer.partition(b"\n")
                    self.rx_buffer = bytearray(remaining)

                    message = line.decode(errors="replace").strip()

                    if message:
                        messages.append(message)

                if len(self.rx_buffer) > 4096:
                    self.rx_buffer.clear()
                    raise RuntimeError("Serial receive buffer overflow")

        return messages

    def close(self):
        if self.connection is not None:
            try:
                self.stop()
            finally:
                self.connection.close()
                self.connection = None


if __name__ == "__main__":
    arduino = ArduinoInterface()

    try:
        arduino.connect()

        for i in range(20):
            arduino.heartbeat()

            for message in arduino.read_messages():
                print("[ARDUINO]", message)

            time.sleep(0.2)

        arduino.emergency_stop()
        time.sleep(0.2)
        print(arduino.read_messages())

        arduino.reset_emergency()
        time.sleep(0.2)
        print(arduino.read_messages())

    finally:
        arduino.close()
        print("[ARDUINO] Disconnected")
