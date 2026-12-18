
"""
Frobot - Rule-based and learned fall detectors.
"""

from collections import deque

import numpy as np

from features import (
    ML_CONSEC,
    ML_THRESHOLD,
    N_FRAMES,
    TARGET_FPS,
    WINDOW_SEC,
    window_features,
)


class RuleBasedDetector:
    def __init__(
        self,
        drop_speed=0.3,
        drop_window=3.0,
        lying_angle=60.0,
        lying_hold=0.5,
        history_sec=0.6,
        lying_aspect=1.2,
        tracking_tolerance=0.15,
    ):
        self.drop_speed = drop_speed
        self.drop_window = drop_window
        self.lying_angle = lying_angle
        self.lying_hold = lying_hold
        self.history_sec = history_sec
        self.lying_aspect = lying_aspect
        self.tracking_tolerance = tracking_tolerance

        self.reset()

    def reset(self):
        self.history = deque()
        self.last_drop = None
        self.lying_since = None
        self.last_valid = None
        self.lying = False
        self.speed = 0.0

    def missing(self, t):
        """Handle unavailable pose measurements."""

        self.history.clear()
        self.lying_since = None
        self.lying = False
        self.speed = 0.0

        if (
            self.last_valid is None
            or t - self.last_valid > self.tracking_tolerance
        ):
            self.reset()

        return False

    def update(self, t, hip_y, angle, aspect):
        """Detect a rapid hip drop followed by lying."""

        if (
            self.last_valid is not None
            and t - self.last_valid > self.tracking_tolerance
        ):
            self.reset()

        self.last_valid = t

        self.history.append((t, hip_y))

        while (
            self.history
            and t - self.history[0][0] > self.history_sec
        ):
            self.history.popleft()

        if len(self.history) > 1:
            dt = self.history[-1][0] - self.history[0][0]

            self.speed = (
                self.history[-1][1] - self.history[0][1]
            ) / max(dt, 1e-3)

            if self.speed > self.drop_speed:
                self.last_drop = t

        self.lying = (
            angle > self.lying_angle
            or aspect > self.lying_aspect
        )

        if self.lying:
            if self.lying_since is None:
                self.lying_since = t
        else:
            self.lying_since = None

        recent_drop = (
            self.last_drop is not None
            and t - self.last_drop < self.drop_window
        )

        held = (
            self.lying_since is not None
            and t - self.lying_since >= self.lying_hold
        )

        return bool(recent_drop and held)


class LearnedDetector:
    def __init__(
        self,
        model_path,
        threshold=ML_THRESHOLD,
        consec=ML_CONSEC,
        interval=0.25,
    ):
        import joblib

        self.model = joblib.load(model_path)
        self.pos_idx = list(self.model.classes_).index(1)
        self.threshold = threshold
        self.consec = consec
        self.interval = interval

        self.reset()

    def reset(self):
        self.buf = deque()
        self.last_eval = -1e9
        self.streak = 0
        self.prob = 0.0

    def update(self, t, vec):
        if vec is not None:
            self.buf.append(
                (t, np.asarray(vec, dtype=float))
            )

        while (
            self.buf
            and t - self.buf[0][0] > WINDOW_SEC + 1.0
        ):
            self.buf.popleft()

        if (
            t - self.last_eval >= self.interval
            and len(self.buf) >= 10
        ):
            ts = np.array([b[0] for b in self.buf])
            X = np.array([b[1] for b in self.buf])

            t_end = ts[-1]

            if t_end - ts[0] >= (N_FRAMES - 1) / TARGET_FPS:
                grid = t_end - (
                    N_FRAMES - 1 - np.arange(N_FRAMES)
                ) / TARGET_FPS

                W = np.column_stack([
                    np.interp(grid, ts, X[:, j])
                    for j in range(X.shape[1])
                ])

                proba = self.model.predict_proba(
                    [window_features(W)]
                )[0]

                self.prob = float(proba[self.pos_idx])

                self.streak = (
                    self.streak + 1
                    if self.prob >= self.threshold
                    else 0
                )

                self.last_eval = t

        return self.streak >= self.consec
