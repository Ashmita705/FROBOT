# Frobot - Shared Voice Service

import sys
import threading
import time
from pathlib import Path
from concurrent.futures import Future

VOICE_DIR = (
    Path(__file__).resolve().parent.parent
    / "ai-4 voice assistant"
)

sys.path.insert(0, str(VOICE_DIR))

import voice_io
from intents import parse_command, normalize
from confirm import confirm_ok
from conversation_service import ConversationService


class VoiceService:

    def __init__(
        self,
        on_command,
        get_emotion=None,
        emergency_active=None
    ):
        self.on_command = on_command
        self.get_emotion = get_emotion or (lambda: "unknown")
        self.emergency_active = emergency_active or (lambda: False)

        self.listener = None
        self.running = threading.Event()
        self.emergency = threading.Event()
        self.lock = threading.Lock()

        self.pending = None
        self.worker = None

        self.announcement = None
        self.last_spoken = None
        self.last_spoken_time = 0

        self.conversation = ConversationService()
        self.conversation_busy = False
        self.conversation_reply = None
        self.generation = 0

    def start(self):
        self.running.set()

        self.worker = threading.Thread(
            target=self.run,
            daemon=True
        )

        self.worker.start()

    def announce(self, text):
        text = text.strip()

        if not text:
            return False

        with self.lock:
            if not self.running.is_set():
                return False

            if self.emergency.is_set():
                return False

            self.announcement = (text, time.monotonic())
            return True

    def cancel_conversation(self):
        with self.lock:
            self.generation += 1
            self.conversation_reply = None

    def start_conversation(self, text):

        if self.emergency_active():
            return

        emotion = self.get_emotion()

        with self.lock:
            if (
                self.conversation_busy
                or self.emergency.is_set()
                or not self.running.is_set()
            ):
                return

            self.conversation_busy = True
            self.conversation_reply = None
            generation = self.generation

        def generate():
            try:
                reply = self.conversation.get_reply(
                    text,
                    emotion
                )

                blocked = self.emergency_active()

                with self.lock:
                    if (
                        self.running.is_set()
                        and not self.emergency.is_set()
                        and not blocked
                        and generation == self.generation
                    ):
                        self.conversation_reply = (
                            reply,
                            time.monotonic()
                        )

            except Exception as error:
                print(
                    f"[CONVERSATION ERROR] "
                    f"{type(error).__name__}"
                )

            finally:
                with self.lock:
                    self.conversation_busy = False

        print(f"[CONVERSATION] {text}")
        print(f"[CONTEXT] Emotion cue: {emotion}")

        threading.Thread(
            target=generate,
            daemon=True
        ).start()

    def speak_conversation(self):

        if self.emergency_active():
            self.cancel_conversation()
            return False

        with self.lock:
            item = self.conversation_reply
            self.conversation_reply = None

        if item is None:
            return False

        reply, created = item

        if time.monotonic() - created > 15:
            return False

        if (
            self.emergency.is_set()
            or self.emergency_active()
            or not self.running.is_set()
        ):
            return False

        print(f"[FROBOT] {reply}")
        voice_io.speak(reply, interrupt_event=self.emergency)

        return True

    def speak_announcement(self):

        if self.emergency_active():
            with self.lock:
                self.announcement = None
            return

        with self.lock:
            if self.emergency.is_set():
                self.announcement = None
                return

            item = self.announcement
            self.announcement = None

        if item is None:
            return

        text, created = item
        now = time.monotonic()

        if now - created > 2:
            print(f"[ANNOUNCEMENT] Expired after {now - created:.2f}s: {text}")
            return

        if (
            text == self.last_spoken
            and now - self.last_spoken_time < 10
        ):
            print(f"[ANNOUNCEMENT] Duplicate skipped: {text}")
            return

        if (
            self.emergency.is_set()
            or self.emergency_active()
            or not self.running.is_set()
        ):
            return

        print(f"[ANNOUNCEMENT] {text}")
        voice_io.speak(text, interrupt_event=self.emergency)

        self.last_spoken = text
        self.last_spoken_time = time.monotonic()

    def request_confirmation(self):
        with self.lock:
            if not self.running.is_set():
                result = Future()
                result.set_result("no_response")
                return result

            if self.pending is not None:
                return self.pending

            self.announcement = None
            self.conversation_reply = None
            self.generation += 1

            self.pending = Future()
            self.emergency.set()

            return self.pending

    def handle_emergency(self):
        with self.lock:
            future = self.pending

        if future is None:
            return

        try:
            answer, heard = confirm_ok(self.listener)

            print(f"[EMERGENCY] Heard: {heard!r}")
            print(f"[EMERGENCY] Result: {answer}")

        except Exception as error:
            print(f"[VOICE ERROR] {error}")
            answer = "no_response"

        with self.lock:
            self.pending = None
            self.announcement = None
            self.emergency.clear()

        future.set_result(answer)

    def route_text(self, text):

        cleaned = normalize(text)

        if cleaned in (
            "resume",
            "resume movement",
            "resume navigation",
            "frobot go"
        ):
            self.cancel_conversation()
            self.on_command("resume")
            return

        intent = parse_command(text)

        if intent in ("stop", "help"):
            self.cancel_conversation()
            self.on_command(intent)
            return

        # Wake phrase identifies conversational requests.
        for wake in (
            "hey frobot",
            "hey robot",
            "frobot",
            "fro bot",
            "robot"
        ):
            if cleaned.startswith(wake + " "):
                message = cleaned[len(wake):].strip()

                if message:
                    self.start_conversation(message)

                return

        # Accept explicit movement phrases only.
        movement_commands = {
            "forward": "forward",
            "go forward": "forward",
            "move forward": "forward",
            "backward": "backward",
            "go backward": "backward",
            "move backward": "backward",
            "left": "left",
            "turn left": "left",
            "right": "right",
            "turn right": "right"
        }

        if cleaned in movement_commands:
            self.cancel_conversation()
            self.on_command(movement_commands[cleaned])

    def run(self):
        try:
            self.listener = voice_io.Listener("tiny.en")
            self.listener.calibrate()

            # Reduce command-biased transcription.
            self.listener.use_prompt = True

            print("[VOICE] Service ready")

            while self.running.is_set():

                if self.emergency.is_set():
                    self.handle_emergency()
                    continue

                if not self.speak_conversation():
                    self.speak_announcement()

                if self.emergency.is_set():
                    continue

                if not self.running.is_set():
                    break

                text = self.listener.listen(timeout=1.0)

                if self.emergency.is_set():
                    continue

                if not self.running.is_set():
                    break

                if text:
                    print(f"[VOICE] Heard: {text!r}")
                    self.route_text(text)
                    continue

                if not self.speak_conversation():
                    self.speak_announcement()

        except Exception as error:
            print(f"[VOICE ERROR] {error}")

        finally:
            with self.lock:
                self.running.clear()
                self.announcement = None
                self.conversation_reply = None
                self.generation += 1

                if self.pending is not None:
                    self.pending.set_result("no_response")
                    self.pending = None

                self.emergency.clear()

    def stop(self):
        self.running.clear()
        self.cancel_conversation()

