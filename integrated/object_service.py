# Frobot - Object Detection Service

import sys
import time
import cv2
from pathlib import Path
from camera_client import CameraClient
from controller_bridge import send_announcement

AI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AI_DIR))

from object_detector import ObjectDetector


def main():
    camera = CameraClient()
    detector = ObjectDetector()
    last_announcement = 0
    last_description = None
    last_inference = 0
    camera_failure_since = None

    try:
        while True:
            now = time.monotonic()

            if now - last_inference < 1.0:
                time.sleep(0.05)
                continue

            ret, frame = camera.read()

            if not ret:
                if camera_failure_since is None:
                    camera_failure_since = time.monotonic()
                    print("[AI-1] Camera temporarily unavailable")

                if time.monotonic() - camera_failure_since >= 5:
                    print("[AI-1] Persistent camera failure")
                    break

                time.sleep(0.2)
                continue

            if camera_failure_since is not None:
                print("[AI-1] Camera recovered")
                camera_failure_since = None

            last_inference = time.monotonic()
            result = detector.detect(frame)
            last_inference = time.monotonic()
            description = result["description"]
            now = time.monotonic()

            changed = description != last_description
            elapsed = now - last_announcement

            if (changed and elapsed >= 2) or elapsed >= 12:
                print("[AI-1]", description)

                if send_announcement(description):
                    last_description = description
                    last_announcement = now
                    print("[AI-1] Announcement queued")
                else:
                    print("[AI-1] Announcement blocked")

    finally:
        camera.release()
        print("[AI-1] Service stopped")


if __name__ == "__main__":
    main()