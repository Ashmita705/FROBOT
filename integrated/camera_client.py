# Frobot - Shared Camera Client

import cv2
import numpy as np
from urllib.request import urlopen

CAMERA_URL = "http://127.0.0.1:8766/frame"


class CameraClient:
    def __init__(self, url=CAMERA_URL):
        self.url = url

    def read(self):
        try:
            with urlopen(self.url, timeout=2) as response:
                data = response.read()

            array = np.frombuffer(data, dtype=np.uint8)
            frame = cv2.imdecode(array, cv2.IMREAD_COLOR)

            return frame is not None, frame

        except Exception as error:
            print(f"[CAMERA CLIENT] {type(error).__name__}: {error}")
            return False, None

    def release(self):
        pass


if __name__ == "__main__":
    camera = CameraClient()

    try:
        while True:
            ret, frame = camera.read()

            if not ret:
                print("[CAMERA CLIENT] Frame unavailable")
                break

            cv2.imshow("Shared Camera Test", frame)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    finally:
        camera.release()
        cv2.destroyAllWindows()