# Frobot - Emotion Detection Service

import sys
import time
from pathlib import Path
from camera_client import CameraClient
from controller_bridge import send_emotion

AI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AI_DIR))

from emotion_detector import EmotionDetector


def main():
    camera = CameraClient()
    detector = EmotionDetector()

    detection_interval = 3
    last_detection = 0
    camera_failure_since = None

    try:
        while True:
            now = time.monotonic()

            if now - last_detection < detection_interval:
                time.sleep(0.1)
                continue

            ret, frame = camera.read()

            if not ret:
                if camera_failure_since is None:
                    camera_failure_since = time.monotonic()
                    print("[AI-2] Camera temporarily unavailable")
                    send_emotion("unknown")

                if time.monotonic() - camera_failure_since >= 5:
                    print("[AI-2] Persistent camera failure")
                    break

                time.sleep(0.2)
                continue

            if camera_failure_since is not None:
                print("[AI-2] Camera recovered")
                camera_failure_since = None

            emotion = detector.detect(frame)
            print(f"[AI-2] Emotion: {emotion}")

            if send_emotion(emotion):
                print("[AI-2] Emotion sent to controller")
            else:
                print("[AI-2] Controller unavailable")

            last_detection = time.monotonic()

    finally:
        camera.release()
        print("[AI-2] Service stopped")


if __name__ == "__main__":
    main()