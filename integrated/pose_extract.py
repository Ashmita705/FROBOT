"""
Pose extraction (MediaPipe + OpenCV).

frame_features(): one frame's landmarks -> feature vector (see features.FRAME_COLS)
process_video(): a whole video file -> (timestamps, per-frame features), cached to disk
"""

import math
import os

import cv2
import mediapipe as mp
import numpy as np

from features import FRAME_COLS

MIN_VISIBILITY = 0.5

mp_pose = mp.solutions.pose
L = mp_pose.PoseLandmark


def frame_features(lm, w, h):
    """Return np.array(FRAME_COLS) or None if the torso isn't clearly visible."""
    need = [L.LEFT_SHOULDER, L.RIGHT_SHOULDER, L.LEFT_HIP, L.RIGHT_HIP]
    if any(lm[p].visibility < MIN_VISIBILITY for p in need):
        return None

    sx = (lm[L.LEFT_SHOULDER].x + lm[L.RIGHT_SHOULDER].x) / 2 * w
    sy = (lm[L.LEFT_SHOULDER].y + lm[L.RIGHT_SHOULDER].y) / 2 * h
    hx = (lm[L.LEFT_HIP].x + lm[L.RIGHT_HIP].x) / 2 * w
    hy = (lm[L.LEFT_HIP].y + lm[L.RIGHT_HIP].y) / 2 * h

    dx, dy = abs(sx - hx), abs(sy - hy)
    torso_angle = math.degrees(math.atan2(dx, dy + 1e-6))      # 0 = upright, 90 = flat

    xs = [p.x * w for p in lm if p.visibility > MIN_VISIBILITY]
    ys = [p.y * h for p in lm if p.visibility > MIN_VISIBILITY]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)

    nose = lm[L.NOSE]
    nose_y = nose.y if nose.visibility >= 0.3 else sy / h

    return np.array([hy / h, sy / h, nose_y, torso_angle, bw / (bh + 1e-6), bh / h], dtype=np.float32)


def process_video(path, cache_dir="cache"):
    """Run pose estimation on every frame. Returns (ts [n], X [n, len(FRAME_COLS)]); NaN rows = no body."""
    os.makedirs(cache_dir, exist_ok=True)
    st = os.stat(path)
    key = path.replace(os.sep, "_").replace(":", "") + f"_{int(st.st_mtime)}_{st.st_size}.npz"
    cache_path = os.path.join(cache_dir, key)
    if os.path.exists(cache_path):
        d = np.load(cache_path)
        return d["ts"], d["X"]

    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or math.isnan(fps) or fps < 1 or fps > 240:
        fps = 30.0

    ts, rows = [], []
    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        i = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            h, w = frame.shape[:2]
            res = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            f = frame_features(res.pose_landmarks.landmark, w, h) if res.pose_landmarks else None
            ts.append(i / fps)
            rows.append(f if f is not None else np.full(len(FRAME_COLS), np.nan, dtype=np.float32))
            i += 1
    cap.release()

    ts = np.array(ts)
    X = np.array(rows) if rows else np.empty((0, len(FRAME_COLS)))
    np.savez(cache_path, ts=ts, X=X)
    return ts, X
