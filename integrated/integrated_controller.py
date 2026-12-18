# Frobot - Integrated Controller
# Central decision-making and emergency coordination
# Raspberry Pi and Arduino integration

import threading
import time

from decision_engine import DecisionEngine
from arduino_interface import ArduinoInterface
from voice_service import VoiceService
from controller_bridge import start_bridge, VALID_EMOTIONS


class FrobotController:

    def __init__(self):
        self.engine = DecisionEngine()
        self.lock = threading.Lock()
        self.fall_lock = threading.Lock()
        self.running = threading.Event()
        self.last_action = None
        self.arduino = ArduinoInterface()
        self.hardware_fault = False
        self.last_fall_health = 0
        self.emergency_ack_until = 0
        self.scan_until = 0
        self.movement_until = 0
        self.confirming = False
        self.server = None

        self.latest_emotion = "unknown"
        self.emotion_timestamp = None
        self.emotion_max_age = 15

        self.engine.manual_stop = True

        self.voice = VoiceService(
    self.handle_command,
    self.get_emotion,
    self.is_emergency_active
)
    def is_emergency_active(self):
        with self.lock:
            return (
                self.engine.emergency
                or self.confirming
                or not self.running.is_set()
            )
    def handle_fall_health(self):
        with self.lock:
            if not self.running.is_set():
                return False
            self.last_fall_health = time.monotonic()
            return True

    def fall_monitor_healthy(self):
        return (
            self.last_fall_health > 0
            and time.monotonic() - self.last_fall_health < 3
        )

    def handle_command(self, command):
        with self.lock:

            if self.hardware_fault and command not in ("stop", "help"):
                print("[SAFETY] Hardware fault. Movement blocked")
                return

            if command not in ("stop", "help") and not self.fall_monitor_healthy():
                print("[SAFETY] Fall monitoring unavailable")
                return

            if self.scan_until and command not in ("stop", "help"):
                print("[SAFETY] Obstacle scan in progress")
                return

            if command == "resume" and (
                self.engine.emergency
                or self.engine.obstacle
                or self.confirming
            ):
                print("[FROBOT] Resume blocked")
                return

            if command in ("forward", "backward", "left", "right"):
                if (
                    self.engine.emergency
                    or self.engine.obstacle
                    or self.engine.manual_stop
                    or self.confirming
                ):
                    print("[FROBOT] Movement blocked")
                    return

            self.engine.receive_command(command)

            if command in ("stop", "help"):
                self.send_priority_stop(
                    "E" if self.engine.emergency else "S"
                )

            print(f"[COMMAND] {command}")

    def send_priority_stop(self, command):
        self.engine.manual_stop = True
        self.engine.voice_command = None
        self.scan_until = 0
        self.movement_until = 0
        try:
            self.arduino.send(command)
            self.last_action = command

            if command == "E":
                self.emergency_ack_until = time.monotonic() + 0.8

            print(f"[HARDWARE] Priority {command}")
        except Exception as error:
            self.hardware_fault = True
            self.engine.set_emergency(True)
            self.engine.manual_stop = True
            self.engine.voice_command = None
            self.running.clear()
            print(f"[HARDWARE ERROR] {error}")

    def handle_announcement(self, text):
        with self.lock:
            if (
                self.engine.emergency
                or self.confirming
                or not self.running.is_set()
            ):
                print("[FROBOT] Announcement blocked")
                return False

            return self.voice.announce(text)

    def handle_emotion(self, emotion):
        with self.lock:
            if (
                emotion not in VALID_EMOTIONS
                or not self.running.is_set()
            ):
                return False

            self.latest_emotion = emotion
            self.emotion_timestamp = time.monotonic()

        print(f"[EMOTION] Updated: {emotion}")
        return True

    def get_emotion(self):
        with self.lock:
            if self.emotion_timestamp is None:
                return "unknown"

            age = time.monotonic() - self.emotion_timestamp

            if age > self.emotion_max_age:
                return "unknown"

            return self.latest_emotion

    def set_obstacle(self, detected):
        with self.lock:
            self.engine.set_obstacle(detected)

            if detected:
                self.engine.voice_command = None
                self.engine.manual_stop = True

        print(f"[OBSTACLE] {detected}")

    def handle_fall(self):
        if not self.fall_lock.acquire(blocking=False):
            return "no_response"

        try:
            with self.lock:
                self.confirming = True
                self.engine.set_emergency(True)
                self.engine.voice_command = None
                self.engine.manual_stop = True
                self.send_priority_stop("E")

            print("[FALL] Fall event received")
            print("[FROBOT] Stop requested")

            future = self.voice.request_confirmation()

            try:
                answer = future.result(timeout=90)
            except Exception:
                answer = "no_response"

            with self.lock:
                self.confirming = False

                if answer == "yes":
                    print("[FROBOT] User reports being okay")
                    print("[FROBOT] Emergency remains latched")
                else:
                    print("[FROBOT] EMERGENCY ALERT")

                self.engine.manual_stop = True
                self.engine.voice_command = None

            return answer

        finally:
            self.fall_lock.release()

    def decision_loop(self):
        try:
            while self.running.is_set():

                with self.lock:
                    self.arduino.heartbeat()

                    for message in self.arduino.read_messages():
                        print(f"[ARDUINO] {message}")

                        if message == "EMERGENCY":
                            self.emergency_ack_until = 0
                            print("[SAFETY] Arduino emergency acknowledged")


                        if (
                            message == "OBSTACLE_OR_UNKNOWN"
                            and self.last_action == "A"
                            and not self.engine.emergency
                            and not self.engine.manual_stop
                        ):
                            self.scan_until = time.monotonic() + 2.0
                            self.engine.voice_command = None
                            self.movement_until = 0
                            continue

                        if message.startswith((
                            "OBSTACLE",
                            "WATCHDOG_STOP",
                            "NAVIGATION_PAUSED",
                            "BLOCKED"
                        )):
                            self.scan_until = 0
                            self.engine.manual_stop = True
                            self.engine.voice_command = None
                            self.movement_until = 0

                        if message == "MOVEMENT_COMPLETE":
                            self.movement_until = 0
                            if self.last_action == "F":
                                self.last_action = None

                        if message == "FROBOT_READY":
                            self.scan_until = 0
                            self.movement_until = 0
                            self.engine.manual_stop = True
                            self.engine.voice_command = None
                            self.last_action = None

                    if (
                        self.emergency_ack_until
                        and time.monotonic() >= self.emergency_ack_until
                    ):
                        self.emergency_ack_until = 0
                        raise RuntimeError("Emergency acknowledgement timeout")

                    if not self.voice.running.is_set():
                        self.engine.manual_stop = True
                        self.engine.voice_command = None

                    if (
                        self.movement_until
                        and time.monotonic() >= self.movement_until
                    ):
                        self.engine.manual_stop = True
                        self.engine.voice_command = None
                        self.movement_until = 0
                        print("[SAFETY] Movement acknowledgement timeout")

                    if not self.fall_monitor_healthy():
                        if not self.engine.manual_stop:
                            print("[SAFETY] Fall monitoring heartbeat lost")
                        self.engine.manual_stop = True
                        self.engine.voice_command = None
                        self.movement_until = 0

                    action, reason = self.engine.decide()

                    if self.engine.emergency:
                        command = "E"
                        self.movement_until = 0

                    elif action == "STOP":
                        self.scan_until = 0
                        command = "S"
                        self.movement_until = 0

                    elif self.scan_until:
                        if time.monotonic() >= self.scan_until:
                            self.scan_until = 0
                            self.engine.manual_stop = True
                            command = "S"
                            print("[SAFETY] Obstacle scan timeout")
                        else:
                            command = self.last_action

                    elif action == "FORWARD":
                        if self.movement_until:
                            command = self.last_action
                            print("[SAFETY] Movement already pending")
                        else:
                            command = "F"
                            self.movement_until = time.monotonic() + 1.2

                    elif action in ("BACKWARD", "LEFT", "RIGHT"):
                        self.engine.manual_stop = True
                        command = "S"
                        self.movement_until = 0
                        print("[SAFETY] Direction not enabled")

                    elif self.movement_until:
                        command = self.last_action

                    else:
                        command = "A"

                    if command != self.last_action:
                        self.arduino.send(command)
                        self.last_action = command

                        if command == "E":
                            self.emergency_ack_until = time.monotonic() + 0.8
                        print(f"[HARDWARE] {command} | {reason}")

                time.sleep(0.1)

        except Exception as error:
            with self.lock:
                self.hardware_fault = True
                self.engine.set_emergency(True)
                self.engine.manual_stop = True
                self.engine.voice_command = None

            print(f"[HARDWARE ERROR] {error}")

            try:
                self.arduino.emergency_stop()
            except Exception:
                pass

            self.running.clear()

    def start(self):
        self.arduino.connect()
        self.server = start_bridge(
            self.handle_fall,
            self.handle_announcement,
            self.handle_emotion,
            self.handle_fall_health
        )

        self.running.set()
        self.voice.start()

        self.worker = threading.Thread(
            target=self.decision_loop,
            daemon=True
        )

        self.worker.start()

    def stop(self):
        with self.lock:
            self.engine.manual_stop = True
            self.engine.voice_command = None

        self.running.clear()
        self.worker.join()
        self.arduino.close()
        self.voice.stop()

        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()

        print("[FROBOT] Stop requested")
        print("[FROBOT] Controller stopped")


if __name__ == "__main__":
    robot = FrobotController()
    robot.start()

    print("\nFROBOT - Integrated Controller")
    print("f : Simulate fall")
    print("o : Simulate obstacle")
    print("c : Clear obstacle")
    print("r : Reset emergency")
    print("e : Display latest emotion")
    print("q : Quit")
    print("Say 'resume navigation' to enable movement.")

    try:
        import os
        import sys
        import time

        try:
            keyboard_enabled = (
                sys.stdin.isatty()
                and os.tcgetpgrp(sys.stdin.fileno()) == os.getpgrp()
            )
        except OSError:
            keyboard_enabled = False

        if not keyboard_enabled:
            print("[FROBOT] Background mode - keyboard controls disabled")

        while robot.running.is_set():
            if not keyboard_enabled:
                time.sleep(0.2)
                continue

            try:
                key = input().strip().lower()
            except (EOFError, OSError):
                keyboard_enabled = False
                print("[FROBOT] Keyboard unavailable - continuing in background")
                continue

            if key == "f":
                robot.handle_fall()

            elif key == "o":
                robot.set_obstacle(True)

            elif key == "c":
                robot.set_obstacle(False)

            elif key == "r":
                with robot.lock:
                    if robot.hardware_fault:
                        print("[SAFETY] Reset blocked: hardware fault")
                    elif not robot.running.is_set():
                        print("[SAFETY] Reset blocked: controller inactive")
                    elif robot.confirming:
                        print("[FROBOT] Confirmation in progress")
                    elif robot.engine.emergency:
                        print("[SAFETY] Emergency reset disabled pending safe recovery verification")
                    else:
                        robot.arduino.reset_emergency()
                        robot.engine.reset_emergency()
                        robot.last_action = None
                        print("[FROBOT] Emergency reset. Remaining stopped.")

            elif key == "e":
                print(f"[FROBOT] Current emotion: {robot.get_emotion()}")

            elif key == "q":
                break

    except KeyboardInterrupt:
        pass

    finally:
        robot.stop()