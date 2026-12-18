# Frobot - Shared Camera Service
# Distributes the latest camera frame to vision modules

import cv2
import time
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 8766


class CameraService:
    def __init__(self, camera_id=0):
        self.cap = cv2.VideoCapture(camera_id, cv2.CAP_V4L2)

        if not self.cap.isOpened():
            self.cap.release()
            raise RuntimeError("Camera not found")

        self.cap.set(
            cv2.CAP_PROP_FOURCC,
            cv2.VideoWriter_fourcc(*"MJPG")
        )
        self.cap.set(cv2.CAP_PROP_FPS, 20)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

        self.frame = None
        self.timestamp = 0
        self.lock = threading.Lock()
        self.running = threading.Event()
        self.running.set()

    def capture(self):
        failures = 0
        while self.running.is_set():
            ret, frame = self.cap.read()

            if not ret:
                failures += 1
                if failures == 1 or failures % 20 == 0:
                    print(f"[CAMERA] Read failures: {failures}")

                with self.lock:
                    self.frame = None
                time.sleep(0.1)
                continue

            if failures:
                print("[CAMERA] Capture recovered")
                failures = 0

            success, encoded = cv2.imencode(
                ".jpg",
                frame,
                [cv2.IMWRITE_JPEG_QUALITY, 85]
            )

            if success:
                with self.lock:
                    self.frame = encoded.tobytes()
                    self.timestamp = time.monotonic()

    def get_frame(self):
        with self.lock:
            if time.monotonic() - self.timestamp > 1:
                return None

            return self.frame

    def start(self):
        self.worker = threading.Thread(
            target=self.capture,
            daemon=True
        )
        self.worker.start()

    def stop(self):
        self.running.clear()
        self.worker.join(timeout=2)
        self.cap.release()


def create_handler(camera):
    class CameraHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/frame":
                self.send_error(404)
                return

            frame = camera.get_frame()

            if frame is None:
                self.send_error(503, "Camera frame unavailable")
                return

            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(frame)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            try:
                self.wfile.write(frame)
            except OSError:
                pass

        def log_message(self, format, *args):
            pass

    return CameraHandler


if __name__ == "__main__":
    camera = CameraService()

    try:
        server = ThreadingHTTPServer(
            (HOST, PORT),
            create_handler(camera)
        )

        camera.start()

        print("[CAMERA] Shared camera service ready")
        print(f"[CAMERA] Listening on http://{HOST}:{PORT}/frame")
        print("Press Ctrl+C to stop.")

        try:
            server.serve_forever()
        finally:
            server.server_close()

    except KeyboardInterrupt:
        pass

    finally:
        camera.stop()
        print("[CAMERA] Service stopped")