# Frobot - Voice Assistant (AI-4)
# English voice commands: forward, backward, left, right, stop, help

import argparse
import csv
import os
from datetime import datetime

import voice_io
from intents import contains, normalize, parse_command
from robot_interface import Robot

WAKE_ALIASES = ["frobot", "fro bot", "robot", "hey robot", "frowbot", "rowbot", "frobo"]
LOG_FILE = "voice_log.csv"


# Save recognized commands and transcription time for evaluation
def log_row(heard, intent, seconds):
    new_file = not os.path.exists(LOG_FILE)

    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)

        if new_file:
            w.writerow(["timestamp", "heard", "intent", "transcribe_sec"])

        w.writerow([
            datetime.now().isoformat(timespec="seconds"),
            heard,
            intent or "",
            f"{seconds:.2f}"
        ])


def has_wake_word(text):
    t = normalize(text)
    return any(contains(t, w) for w in WAKE_ALIASES)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="base", help="tiny | base | small")
    ap.add_argument("--device", type=int, default=None, help="microphone device number")
    ap.add_argument("--wake", action="store_true", help="require wake word")
    ap.add_argument("--no-tts", action="store_true", help="disable speech output")
    ap.add_argument("--confirm-demo", action="store_true", help="test emergency confirmation")
    ap.add_argument("--list-devices", action="store_true")
    args = ap.parse_args()

    if args.list_devices:
        import sounddevice as sd
        print(sd.query_devices())
        return

    voice_io.TTS_ENABLED = not args.no_tts
    listener = voice_io.Listener(args.model, args.device)
    listener.calibrate()

    # Emergency confirmation for fall detection
    if args.confirm_demo:
        from confirm import confirm_ok

        answer, heard = confirm_ok(listener)
        print(f"\nResult: {answer}   (heard: {heard!r})")
        print("-> 'no' and 'no_response' should trigger the alarm; only 'yes' cancels it.")
        return

    robot = Robot()
    voice_io.speak("Frobot voice assistant ready.")
    print("\nListening... (Ctrl+C to quit)")

    try:
        while True:
            text = listener.listen()

            if not text:
                continue

            print(f"Heard: {text!r}  ({listener.last_transcribe_sec:.1f}s)")

            if args.wake and not has_wake_word(text):
                log_row(text, None, listener.last_transcribe_sec)
                continue

            intent = parse_command(text)
            log_row(text, intent, listener.last_transcribe_sec)

            if intent:
                print(f"Intent: {intent}")
                voice_io.speak(robot.execute(intent))
            else:
                voice_io.speak("Sorry, I didn't catch a command.")

    except KeyboardInterrupt:
        print("\nGoodbye.")


if __name__ == "__main__":
    main()
