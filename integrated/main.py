import subprocess
import socket
import os
import signal
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent

VOICE_DIR = ROOT
FALL_DIR = ROOT
VOICE_PYTHON = sys.executable
FALL_PYTHON = sys.executable

processes = []


def start_service(name, python, script, folder, args=None):
    print(f"[FROBOT] Starting {name}...")

    process = subprocess.Popen(
        [str(python), "-u", str(script), *(args or [])],
        cwd=str(folder),
        stdin=None if script.name == "integrated_controller.py" else subprocess.DEVNULL,
        start_new_session=True
    )

    processes.append((name, process))
    return process


def wait_for_camera(process, timeout=30):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Camera service stopped: exit code {process.returncode}")

        try:
            with urllib.request.urlopen(
                "http://127.0.0.1:8766/frame",
                timeout=2
            ) as response:
                if response.status == 200:
                    print("[FROBOT] Camera ready")
                    return
        except OSError:
            time.sleep(0.5)

    raise RuntimeError("Camera startup timed out")


def shutdown_requested(signum, frame):
    raise KeyboardInterrupt


def check_ports():
    for port in (8765, 8766):
        with socket.socket() as sock:
            sock.settimeout(0.5)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                raise RuntimeError(
                    f"Port {port} already occupied. Check old services."
                )


def check_services():
    for name, process in processes:
        if process.poll() is not None:
            raise RuntimeError(
                f"{name} stopped: exit code {process.returncode}"
            )


def stop_all():
    # Prevent repeated interrupts from cancelling cleanup.
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, signal.SIG_IGN)

    print("\n[FROBOT] Shutting down services...")

    # Stop the controller first to end motor heartbeats.
    ordered = sorted(
        reversed(processes),
        key=lambda item: 0 if item[0].startswith(
            "Integrated controller"
        ) else 1
    )

    for name, process in ordered:
        if process.poll() is None:
            print(f"[FROBOT] Stopping {name}")

            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()

    print("[FROBOT] All services stopped")


def main():
    print("=" * 45)
    print("FROBOT - Accessibility Companion Robot")
    print("Integrated AI System - Simulation Mode")
    print("=" * 45)

    try:
        check_ports()
        camera = start_service(
            "Shared camera",
            sys.executable,
            ROOT / "camera_service.py",
            ROOT
        )

        wait_for_camera(camera)

        start_service(
            "Integrated controller and voice assistant",
            VOICE_PYTHON,
            ROOT / "integrated_controller.py",
            ROOT
        )

        time.sleep(10)
        check_services()

        start_service(
            "Object detection",
            sys.executable,
            ROOT / "object_service.py",
            ROOT
        )

        time.sleep(2)
        check_services()

        start_service(
            "Emotion detection",
            sys.executable,
            ROOT / "emotion_service.py",
            ROOT
        )

        time.sleep(2)
        check_services()

        start_service(
            "Fall detection",
            FALL_PYTHON,
            FALL_DIR / "fall_integrated.py",
            FALL_DIR,
            ["--simulate"]
        )

        print("\n[FROBOT] All services launched")
        print("[FROBOT] Monitoring services")
        print("[FROBOT] Press Ctrl+C here to stop everything")

        while True:
            for name, process in processes:
                if process.poll() is not None:
                    raise RuntimeError(f"{name} stopped: exit code {process.returncode}")

            time.sleep(1)

    except KeyboardInterrupt:
        print("\n[FROBOT] Shutdown requested")

    except Exception as error:
        print(f"[FROBOT ERROR] {error}")

    finally:
        stop_all()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, shutdown_requested)
    signal.signal(signal.SIGHUP, shutdown_requested)
    main()