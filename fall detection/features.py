"""
Shared feature code (numpy only, no OpenCV/MediaPipe needed).

Per-frame pose features -> resampled to a fixed rate -> sliding windows -> window features.
Used identically by training/evaluation (train_eval.py) and by the live detector (detectors.py).
"""

import numpy as np

# ---------------- Windowing parameters ----------------
TARGET_FPS = 15
WINDOW_SEC = 2.0
N_FRAMES = int(WINDOW_SEC * TARGET_FPS)   # 30 frames per window
STRIDE = 4                                 # ~0.27 s between windows
POST_FALL_SEC = 3.0                        # windows ending this long after the fall are "fall" windows

# Clip-level decision rule for the learned model
ML_THRESHOLD = 0.5                         # window probability needed to count as "fall"
ML_CONSEC = 2                              # consecutive windows needed to raise an alarm

# ---------------- Per-frame columns ----------------
FRAME_COLS = ["hip_y", "shoulder_y", "nose_y", "torso_angle", "aspect", "box_h"]
HIP, SHOULDER, NOSE, ANGLE, ASPECT, BOXH = range(len(FRAME_COLS))

_STATS = ["mean", "std", "min", "max", "last", "delta"]
FEATURE_NAMES = [f"{c}_{s}" for c in FRAME_COLS for s in _STATS] + [
    "max_hip_drop_speed",
    "mean_motion",
]


def valid_rows(ts, X):
    """Drop frames where the body wasn't visible (NaN rows)."""
    ts = np.asarray(ts, dtype=float)
    X = np.asarray(X, dtype=float)
    if X.size == 0:
        return np.empty(0), np.empty((0, len(FRAME_COLS)))
    ok = ~np.isnan(X).any(axis=1)
    return ts[ok], X[ok]


def resample(ts, X, fps=TARGET_FPS):
    """Drop invisible frames, then interpolate onto a uniform fps grid."""
    ts, X = valid_rows(ts, X)
    if len(ts) < 2 or ts[-1] - ts[0] < 1.0 / fps:
        return np.empty(0), np.empty((0, len(FRAME_COLS)))
    grid = np.arange(ts[0], ts[-1], 1.0 / fps)
    out = np.column_stack([np.interp(grid, ts, X[:, j]) for j in range(X.shape[1])])
    return grid, out


def smooth(x, k=5):
    """Moving average with edge padding (no start/end artefacts)."""
    p = np.pad(x, (k // 2, k // 2), mode="edge")
    return np.convolve(p, np.ones(k) / k, mode="valid")


def window_features(W):
    """W: (N_FRAMES, n_cols) array at TARGET_FPS -> 1-D feature vector."""
    feats = []
    for j in range(W.shape[1]):
        c = W[:, j]
        feats += [c.mean(), c.std(), c.min(), c.max(), c[-1], c[-1] - c[0]]
    hip_v = np.gradient(W[:, HIP]) * TARGET_FPS
    feats.append(hip_v.max())                              # fastest downward hip motion
    feats.append(np.abs(np.diff(W, axis=0)).mean())        # overall movement in the window
    return np.array(feats, dtype=np.float32)


def make_windows(ts, X):
    """Return (features [n, d], window_end_times [n]) for one clip."""
    grid, R = resample(ts, X)
    d = len(FEATURE_NAMES)
    if len(grid) < N_FRAMES:
        return np.empty((0, d), dtype=np.float32), np.empty(0)
    feats, ends = [], []
    for s in range(0, len(grid) - N_FRAMES + 1, STRIDE):
        feats.append(window_features(R[s:s + N_FRAMES]))
        ends.append(grid[s + N_FRAMES - 1])
    return np.array(feats, dtype=np.float32), np.array(ends)


def estimate_fall_time(ts, X):
    """Weak label: time of the fastest downward hip movement. Returns (time, speed) or (None, 0)."""
    grid, R = resample(ts, X)
    if len(grid) < 5:
        return None, 0.0
    hip = smooth(R[:, HIP], 5)
    vel = np.gradient(hip) * TARGET_FPS
    i = int(np.argmax(vel))
    return float(grid[i]), float(vel[i])
