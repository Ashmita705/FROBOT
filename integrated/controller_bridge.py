# Frobot - Local Controller Bridge
# Fall events, speech announcements and emotion updates

import socket
import threading
import socketserver

HOST = "127.0.0.1"
PORT = 8765
TIMEOUT = 95

VALID_EMOTIONS = {
    "angry",
    "disgust",
    "fear",
    "happy",
    "sad",
    "surprise",
    "neutral",
    "unknown"
}


def request_confirmation():
    try:
        with socket.create_connection(
            (HOST, PORT), timeout=3
        ) as connection:

            connection.settimeout(TIMEOUT)
            connection.sendall(b"FALL\n")

            with connection.makefile("rb") as stream:
                answer = stream.readline(128).decode().strip()

            if answer in ("yes", "no", "no_response"):
                return answer

    except (OSError, UnicodeError) as error:
        print(f"[BRIDGE ERROR] {error}")

    return "no_response"


def send_announcement(text):
    text = " ".join(text.split())[:300]

    if not text:
        return False

    try:
        with socket.create_connection(
            (HOST, PORT), timeout=3
        ) as connection:

            connection.settimeout(3)

            message = f"ANNOUNCE {text}\n"
            connection.sendall(message.encode("utf-8"))

            with connection.makefile("rb") as stream:
                answer = stream.readline(128).decode().strip()

            return answer == "accepted"

    except (OSError, UnicodeError) as error:
        print(f"[BRIDGE ERROR] {error}")

    return False


def send_emotion(emotion):
    emotion = emotion.strip().lower()

    if emotion not in VALID_EMOTIONS:
        return False

    try:
        with socket.create_connection(
            (HOST, PORT), timeout=3
        ) as connection:

            connection.settimeout(3)

            message = f"EMOTION {emotion}\n"
            connection.sendall(message.encode("utf-8"))

            with connection.makefile("rb") as stream:
                answer = stream.readline(128).decode().strip()

            return answer == "accepted"

    except (OSError, UnicodeError) as error:
        print(f"[BRIDGE ERROR] {error}")

    return False


def send_fall_health():
    try:
        with socket.create_connection(
            (HOST, PORT), timeout=0.5
        ) as connection:
            connection.settimeout(0.5)
            connection.sendall(b"FALL_HEALTH\n")
            with connection.makefile("rb") as stream:
                return stream.readline(128).strip() == b"accepted"
    except OSError:
        return False


class ControllerServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_bridge(
    on_fall,
    on_announcement=None,
    on_emotion=None,
    on_fall_health=None
):

    class Handler(socketserver.StreamRequestHandler):

        def handle(self):
            self.request.settimeout(5)

            try:
                message = self.rfile.readline(2048).decode().strip()

                if message == "FALL_HEALTH":
                    accepted = (
                        on_fall_health is not None
                        and on_fall_health()
                    )
                    self.wfile.write(
                        b"accepted\n" if accepted else b"blocked\n"
                    )

                elif message == "FALL":

                    print("[BRIDGE] Fall event received")

                    answer = on_fall()

                    if answer not in (
                        "yes", "no", "no_response"
                    ):
                        answer = "no_response"

                    self.wfile.write(
                        (answer + "\n").encode()
                    )

                elif message.startswith("ANNOUNCE "):

                    text = message[len("ANNOUNCE "):].strip()

                    if (
                        text
                        and len(text) <= 300
                        and on_announcement is not None
                    ):
                        accepted = on_announcement(text)
                    else:
                        accepted = False

                    answer = (
                        "accepted" if accepted else "blocked"
                    )

                    self.wfile.write(
                        (answer + "\n").encode()
                    )

                elif message.startswith("EMOTION "):

                    emotion = message[len("EMOTION "):].strip()

                    if (
                        emotion in VALID_EMOTIONS
                        and on_emotion is not None
                    ):
                        accepted = on_emotion(emotion)
                    else:
                        accepted = False

                    answer = (
                        "accepted" if accepted else "blocked"
                    )

                    self.wfile.write(
                        (answer + "\n").encode()
                    )

                else:
                    self.wfile.write(b"invalid\n")

            except Exception as error:
                print(f"[BRIDGE ERROR] {error}")

    server = ControllerServer((HOST, PORT), Handler)

    worker = threading.Thread(
        target=server.serve_forever,
        daemon=True
    )

    worker.start()

    print(f"[BRIDGE] Listening on {HOST}:{PORT}")

    return server


if __name__ == "__main__":

    def test_fall():
        print("[TEST] Fall event received")
        return "yes"

    def test_announcement(text):
        print(f"[TEST ANNOUNCEMENT] {text}")
        return True

    def test_emotion(emotion):
        print(f"[TEST EMOTION] {emotion}")
        return True

    server = start_bridge(
        test_fall,
        test_announcement,
        test_emotion
    )

    try:
        input("Press Enter to stop the test server.\n")

    finally:
        server.shutdown()
        server.server_close()