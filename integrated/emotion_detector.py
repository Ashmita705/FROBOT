# Frobot - Emotion Detection Module

import os
os.environ["TF_NUM_INTRAOP_THREADS"] = "2"
os.environ["TF_NUM_INTEROP_THREADS"] = "1"

import os
os.environ["TF_NUM_INTRAOP_THREADS"] = "2"
os.environ["TF_NUM_INTEROP_THREADS"] = "1"

from deepface import DeepFace


class EmotionDetector:

    def __init__(self):
        print("[AI-2] Emotion detector initialized")

    def detect(self, frame):
        try:
            results = DeepFace.analyze(
                frame,
                actions=["emotion"],
                enforce_detection=True,
                silent=True
            )

            if not results:
                return "unknown"

            result = results[0]

            return result.get(
                "dominant_emotion",
                "unknown"
            )

        except ValueError:
            return "unknown"

        except Exception as error:
            print(f"[AI-2 ERROR] {error}")
            return "unknown"