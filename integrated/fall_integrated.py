"""
Frobot - Fall Detection System (AI-3)

Real-time fall detection using MediaPipe pose estimation.

Supports rule-based detection and an optional trained Random Forest model.
Includes audible alerts, movement monitoring, recovery detection,
CSV logging and optional Telegram notifications.
"""

import argparse
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from controller_bridge import request_confirmation, send_fall_health
from camera_client import CameraClient
import csv
import os
import threading
import time
from datetime import datetime

import cv2
import mediapipe as mp

from detectors import LearnedDetector, RuleBasedDetector
from features import ANGLE, ASPECT, HIP
from pose_extract import frame_features

try:
    import requests
except ImportError:
    requests = None


# Detection settings
NO_MOVEMENT_SEC = 10.0
MOVEMENT_THRESHOLD = 0.005
RECOVER_SEC = 2.0

LOG_FILE = "fall_log.csv"
SNAPSHOT_DIR = "fall_events"

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

mp_pose = mp.solutions.pose
mp_draw = mp.solutions.drawing_utils


# Audible alerts
try:
    import winsound

    def beep(n=1):
        def play():
            for _ in range(n):
                winsound.Beep(1200, 350)

        threading.Thread(target=play, daemon=True).start()

except ImportError:
    def beep(n=1):
        print("\a" * n, end="", flush=True)


# Event logging
def log_event(event, detail=""):
    new_file = not os.path.exists(LOG_FILE)

    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.writer(f)

        if new_file:
            writer.writerow(["timestamp", "event", "detail"])

        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),
            event,
            detail
        ])

    print(f"[{event}] {detail}")


# Optional Telegram notifications
def send_telegram(text, image_path=None):
    if not (BOT_TOKEN and CHAT_ID and requests):
        return

    def send():
        try:
            base = f"https://api.telegram.org/bot{BOT_TOKEN}"

            if image_path:
                with open(image_path, "rb") as img:
                    response = requests.post(
                        f"{base}/sendPhoto",
                        data={
                            "chat_id": CHAT_ID,
                            "caption": text
                        },
                        files={"photo": img},
                        timeout=10
                    )
            else:
                response = requests.post(
                    f"{base}/sendMessage",
                    data={
                        "chat_id": CHAT_ID,
                        "text": text
                    },
                    timeout=10
                )

            response.raise_for_status()

            if not response.json().get("ok"):
                raise RuntimeError("Telegram rejected the message.")

        except Exception as e:
            print(f"Telegram send failed: {type(e).__name__}")

    threading.Thread(target=send, daemon=True).start()


def save_snapshot(frame):
    os.makedirs(SNAPSHOT_DIR, exist_ok=True)

    filename = datetime.now().strftime(
        "fall_%Y%m%d_%H%M%S_%f.jpg"
    )

    path = os.path.join(SNAPSHOT_DIR, filename)

    if cv2.imwrite(path, frame):
        return path

    print("Could not save snapshot.")
    return None


# Calculate movement between consecutive frames
def landmark_motion(lm, prev):
    current = [(p.x, p.y) for p in lm]

    if prev is None:
        return 0.0, current

    total = sum(
        abs(c[0] - p[0]) + abs(c[1] - p[1])
        for c, p in zip(current, prev)
    )

    return total / len(current), current


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--model",
        default=None,
        help="Path to trained fall_model.joblib"
    )

    parser.add_argument(
        "--camera",
        type=int,
        default=0
    )

    parser.add_argument("--simulate", action="store_true")
    args = parser.parse_args()

    global BOT_TOKEN, CHAT_ID, LOG_FILE, SNAPSHOT_DIR
    if args.simulate:
        BOT_TOKEN = CHAT_ID = None
        LOG_FILE = "simulation_fall_log.csv"
        SNAPSHOT_DIR = "simulation_fall_events"

    rule = RuleBasedDetector()
    learned = LearnedDetector(args.model) if args.model else None

    mode = "learned model" if learned else "rule-based"

    cap = CameraClient()
    last_health = 0

    if not cap.read()[0]:
        print("Could not open webcam.")
        cap.release()
        return

    if not (BOT_TOKEN and CHAT_ID and requests):
        print("Telegram alerts OFF.")

    log_event("START", f"Fall detection started ({mode})")

    state = "NORMAL"

    motion_ema = 1.0
    prev_landmarks = None

    motionless_since = None
    upright_since = None

    escalated = False
    tracking_lost = False
    executor = ThreadPoolExecutor(max_workers=1)
    pending = None
    simulate_fall = False
    emergency_reason = "NO MOVEMENT"

    try:
        with mp_pose.Pose(
            model_complexity=0,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        ) as pose:

            while True:
                ok, frame = cap.read()

                if not ok:
                    rule.missing(time.monotonic())
                    if learned is not None:
                        learned.reset()
                    prev_landmarks = None
                    motionless_since = None
                    upright_since = None
                    time.sleep(0.2)
                    continue

                frame = cv2.flip(frame, 1)
                h, w = frame.shape[:2]

                now = time.monotonic()

                result = pose.process(
                    cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                )

                if time.monotonic() - last_health >= 1:
                    send_fall_health()
                    last_health = time.monotonic()

                status = "No person detected"
                color = (200, 200, 200)

                vec = None
                fired = False

                # Extract body landmarks
                if result.pose_landmarks:
                    lm = result.pose_landmarks.landmark

                    mp_draw.draw_landmarks(
                        frame,
                        result.pose_landmarks,
                        mp_pose.POSE_CONNECTIONS
                    )

                    vec = frame_features(lm, w, h)

                    if vec is not None:
                        motion, prev_landmarks = landmark_motion(
                            lm, prev_landmarks
                        )

                        motion_ema = (
                            0.8 * motion_ema + 0.2 * motion
                        )

                # Reset tracking timers when pose data is unavailable
                if vec is None:
                    prev_landmarks = None
                    motion_ema = 1.0

                    motionless_since = None
                    upright_since = None

                    rule.missing(now)

                    if learned:
                        learned.reset()

                    if state == "FALL" and not tracking_lost:
                        log_event(
                            "TRACKING_LOST",
                            "Person no longer clearly visible after fall"
                        )

                        send_telegram(
                            "Frobot lost sight of the person after "
                            "a detected fall. Please check on them."
                        )

                    tracking_lost = True

                else:
                    tracking_lost = False

                    # Rule-based fall detection
                    rule_fired = rule.update(
                        now,
                        vec[HIP],
                        vec[ANGLE],
                        vec[ASPECT]
                    )

                    lying = rule.lying

                    upright = (
                        vec[ANGLE] < 25
                        and vec[ASPECT] < 0.8
                    )

                    if lying:
                        status = "Lying"
                        color = (0, 165, 255)

                    elif upright:
                        status = "Upright"
                        color = (0, 200, 0)

                    else:
                        status = "Other posture"
                        color = (0, 255, 255)

                    fired = rule_fired

                    # Optional learned detector
                    if learned:
                        fired = learned.update(now, vec)

                    cv2.putText(
                        frame,
                        f"Torso angle: {vec[ANGLE]:.0f} deg",
                        (10, h - 15),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 255, 255),
                        2
                    )

                    cv2.putText(
                        frame,
                        f"Drop speed: {rule.speed:.2f}",
                        (10, h - 75),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 255, 0),
                        2
                    )

                    # Monitor movement after a detected fall
                    if state == "FALL":

                        if motion_ema < MOVEMENT_THRESHOLD:

                            if motionless_since is None:
                                motionless_since = now

                            elapsed = now - motionless_since

                            if (
                                not escalated
                                and elapsed >= NO_MOVEMENT_SEC
                            ):
                                escalated = True

                                snap = save_snapshot(frame)

                                beep(3)

                                log_event(
                                    "NO_MOVEMENT",
                                    f"No detected movement for "
                                    f"{NO_MOVEMENT_SEC:.0f}s after fall"
                                )

                                send_telegram(
                                    "EMERGENCY: No movement detected "
                                    "after a suspected fall. "
                                    "Please check immediately.",
                                    snap
                                )

                        else:
                            motionless_since = None

                        # Detect sustained upright posture
                        if upright:

                            if upright_since is None:
                                upright_since = now

                            if now - upright_since >= RECOVER_SEC and pending is None and not escalated:

                                log_event(
                                    "RECOVERED",
                                    "Upright posture detected"
                                )

                                send_telegram(
                                    "Frobot detected an upright posture "
                                    "after the fall. Please verify "
                                    "the person's condition."
                                )

                                state = "NORMAL"

                                escalated = False
                                motionless_since = None
                                upright_since = None

                                rule.reset()

                                if learned:
                                    learned.reset()

                                fired = False

                        else:
                            upright_since = None

                # Display learned model probability
                if learned:
                    cv2.putText(
                        frame,
                        f"P(fall) = {learned.prob:.2f}",
                        (10, h - 45),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 255, 0),
                        2
                    )

                # Consume confirmation without blocking camera processing
                if pending is not None and pending.done():
                    try:
                        answer = pending.result()
                    except Exception:
                        answer = "no_response"
                    pending = None
                    log_event("VOICE_CONFIRMATION", answer)
                    if answer != "yes":
                        if not escalated:
                            beep(3)
                            send_telegram("EMERGENCY: Voice confirmation failed or help requested.")
                        escalated = True
                        emergency_reason = "VOICE ALERT"
                        state = "FALL"

                if simulate_fall:
                    fired = True
                    simulate_fall = False

                # Trigger a new fall alert
                if state == "NORMAL" and fired and pending is None:

                    state = "FALL"
                    emergency_reason = "NO MOVEMENT"

                    escalated = False
                    motionless_since = None
                    upright_since = None

                    pending = executor.submit(request_confirmation)
                    print("[FALL] Emergency request submitted")

                    snap = save_snapshot(frame)

                    beep()

                    log_event(
                        "FALL",
                        f"Mode: {mode}, snapshot: {snap}"
                    )

                    send_telegram(
                        "Possible fall detected by Frobot. "
                        "Monitoring for movement.",
                        snap
                    )


                # Display detection status
                if state == "FALL":

                    if escalated:
                        message = f"EMERGENCY: {emergency_reason}"

                    elif tracking_lost:
                        message = "FALL ALERT: TRACKING LOST"

                    else:
                        message = "POSSIBLE FALL DETECTED!"

                    cv2.rectangle(
                        frame,
                        (0, 0),
                        (w, 70),
                        (0, 0, 200),
                        -1
                    )

                    cv2.putText(
                        frame,
                        message,
                        (10, 45),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.85,
                        (255, 255, 255),
                        2
                    )

                    if motionless_since is not None and not escalated:

                        remaining = max(
                            0,
                            NO_MOVEMENT_SEC -
                            (now - motionless_since)
                        )

                        cv2.putText(
                            frame,
                            f"Escalating in {remaining:.0f}s",
                            (20, 100),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.7,
                            (0, 0, 255),
                            2
                        )

                else:
                    cv2.putText(
                        frame,
                        f"Status: {status} [{mode}]",
                        (10, 35),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        color,
                        2
                    )

                key = -1

                if key == ord("q"):
                    break

                if key == ord("f") and args.simulate and state == "NORMAL" and pending is None:
                    simulate_fall = True

                if key == ord("r") and pending is None:
                    state = "NORMAL"

                    rule.reset()

                    if learned:
                        learned.reset()

                    motionless_since = None
                    upright_since = None
                    prev_landmarks = None
                    motion_ema = 1.0

                    escalated = False
                    tracking_lost = False

                    log_event("RESET", "Manual reset")

    finally:
        cap.release()
        executor.shutdown(wait=True)

        log_event("STOP", "Fall detection stopped")


if __name__ == "__main__":
    main()

