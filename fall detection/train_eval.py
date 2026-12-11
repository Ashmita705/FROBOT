"""Frobot AI-3: training and evaluation for local video clips."""

import argparse
import csv
import glob
import os

import numpy as np

from detectors import RuleBasedDetector
from features import (
    ANGLE,
    ASPECT,
    FEATURE_NAMES,
    HIP,
    ML_CONSEC,
    ML_THRESHOLD,
    POST_FALL_SEC,
    estimate_fall_time,
    make_windows,
    valid_rows,
)

VIDEO_EXT = (".mp4", ".avi", ".mov", ".mkv", ".webm")


# Load clips and fall timestamps
def load_annotations(dataset_dir):
    path = os.path.join(dataset_dir, "annotations.csv")
    ann = {}
    if os.path.exists(path):
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                try:
                    ann[row["clip"].strip()] = float(row["fall_sec"])
                except (KeyError, ValueError):
                    pass
    return ann


def load_clips(dataset_dir, cache_dir="cache"):
    from pose_extract import process_video

    ann = load_annotations(dataset_dir)
    clips = []
    for folder, label in (("no_fall", 0), ("fall", 1)):
        paths = sorted(p for p in glob.glob(os.path.join(dataset_dir, folder, "*"))
                       if p.lower().endswith(VIDEO_EXT))
        for p in paths:
            print(f"Extracting poses: {p}")
            ts, X = process_video(p, cache_dir)
            name = os.path.basename(p)
            clips.append(dict(name=f"{folder}/{name}", label=label, ts=ts, X=X,
                              fall_sec=ann.get(name)))
    return clips


# Label training windows
def build_windows(clips):
    for c in clips:
        F, ends = make_windows(c["ts"], c["X"])
        y = np.zeros(len(F), dtype=int)
        c["t_fall"] = None
        if len(F) == 0:
            print(f"WARNING: {c['name']} has no usable windows (too short or body not visible)")
        elif c["label"] == 1:
            t_fall = c["fall_sec"]
            if t_fall is None:
                t_fall, speed = estimate_fall_time(c["ts"], c["X"])
                if t_fall is None or speed < 0.2:
            print(f"WARNING: {c['name']} has no usable windows (too short or body not visible)")
        elif c["label"] == 1:
            t_fall = c["fall_sec"]
            if t_fall is None:
                t_fall, speed = estimate_fall_time(c["ts"], c["X"])
                if t_fall is None or speed < 0.2:
                    print(f"WARNING: no clear drop found in {c['name']} - add it to annotations.csv")
            if t_fall is not None:
                y = ((ends >= t_fall) & (ends <= t_fall + POST_FALL_SEC)).astype(int)
            c["t_fall"] = t_fall
        c.update(F=F, ends=ends, y=y)


def clip_positive(probs, thr=ML_THRESHOLD, consec=ML_CONSEC):
    run = 0
    for p in probs:
        run = run + 1 if p >= thr else 0
        if run >= consec:
            return True
    return False


def rule_predict(clip):
    det = RuleBasedDetector()
    ts, X = valid_rows(clip["ts"], clip["X"])
    for t, row in zip(ts, X):
        if det.update(t, row[HIP], row[ANGLE], row[ASPECT]):
            return 1
    return 0


def make_model(seed):
    from sklearn.ensemble import RandomForestClassifier
    return RandomForestClassifier(n_estimators=300, min_samples_leaf=2,
                                  class_weight="balanced", random_state=seed, n_jobs=-1)


def stack(clips, idx):
    use = [i for i in idx if len(clips[i]["F"])]
    return (np.vstack([clips[i]["F"] for i in use]),
            np.concatenate([clips[i]["y"] for i in use]))


def clip_metrics(y_true, y_pred):
    from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
    p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, average="binary", zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return dict(precision=p, recall=r, f1=f, accuracy=(tp + tn) / len(y_true),
                tp=int(tp), fp=int(fp), fn=int(fn), tn=int(tn))


def duration(c):
    ts, _ = valid_rows(c["ts"], c["X"])
    return float(ts[-1] - ts[0]) if len(ts) > 1 else 0.0


# Cross-validation
def evaluate(clips, out_dir="results", model_path="fall_model.joblib", seed=42):
    from sklearn.metrics import precision_recall_fscore_support, roc_auc_score
    from sklearn.model_selection import StratifiedGroupKFold

    build_windows(clips)
    y_clip = np.array([c["label"] for c in clips])
    n_pos, n_neg = int(y_clip.sum()), int((1 - y_clip).sum())
    if min(n_pos, n_neg) < 2:
        raise SystemExit(f"Need at least 2 clips per class (have {n_pos} fall, {n_neg} no_fall). "
                         "Aim for 15+ of each.")
    if len(clips) < 20:
        print("NOTE: fewer than 20 clips - treat the numbers as indicative, not conclusive.")

    k = min(5, n_pos, n_neg)
    idx = np.arange(len(clips))

    rules_pred = np.array([rule_predict(c) for c in clips])
    ml_pred = np.zeros(len(clips), dtype=int)
    win_true, win_prob = [], []

    skf = StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=seed)
    for tr, te in skf.split(idx, y_clip, groups=idx):
        Xtr, ytr = stack(clips, tr)
        if len(np.unique(ytr)) < 2:
            raise SystemExit("Training windows contain only one class - check your clips/annotations.")
        model = make_model(seed).fit(Xtr, ytr)
        for i in te:
            c = clips[i]
            if not len(c["F"]):
                continue
            probs = model.predict_proba(c["F"])[:, 1]
            ml_pred[i] = int(clip_positive(probs))
            win_true.extend(c["y"].tolist())
            win_prob.extend(probs.tolist())

    m_rules = clip_metrics(y_clip, rules_pred)
    m_ml = clip_metrics(y_clip, ml_pred)

    win_true, win_prob = np.array(win_true), np.array(win_prob)
    wp, wr, wf, _ = precision_recall_fscore_support(win_true, win_prob >= ML_THRESHOLD,
                                                    average="binary", zero_division=0)
    try:
        auc = roc_auc_score(win_true, win_prob)
    except ValueError:
        auc = float("nan")

    # Fit the export model on all supplied clips
    Xall, yall = stack(clips, idx)
    final = make_model(seed).fit(Xall, yall)
    import joblib
    joblib.dump(final, model_path)
    top = sorted(zip(FEATURE_NAMES, final.feature_importances_), key=lambda x: -x[1])[:8]

    os.makedirs(out_dir, exist_ok=True)
    no_fall_min = sum(duration(c) for c in clips if c["label"] == 0) / 60.0
    write_report(out_dir, clips, y_clip, rules_pred, ml_pred, m_rules, m_ml,
                 (wp, wr, wf, auc, len(win_true)), top, no_fall_min, k, n_pos, n_neg)
    plot_confusions(out_dir, m_rules, m_ml)

    print(f"\nRules  : P={m_rules['precision']:.2f} R={m_rules['recall']:.2f} F1={m_rules['f1']:.2f}")
    print(f"Learned: P={m_ml['precision']:.2f} R={m_ml['recall']:.2f} F1={m_ml['f1']:.2f}")
    print(f"Report: {os.path.join(out_dir, 'results.md')}   Model: {model_path}")
    return m_rules, m_ml


def write_report(out_dir, clips, y_clip, rules_pred, ml_pred, m_rules, m_ml,
                 win, top, no_fall_min, k, n_pos, n_neg):
    wp, wr, wf, auc, n_win = win

    def row(name, m):
        return (f"| {name} | {m['precision']:.2f} | {m['recall']:.2f} | {m['f1']:.2f} | "
                f"{m['accuracy']:.2f} | {m['tp']} | {m['fp']} | {m['fn']} | {m['tn']} |")

    lines = [
        "# Fall detection - evaluation results",
        "",
        f"Dataset: **{n_pos} fall clips, {n_neg} non-fall clips** "
        f"({no_fall_min:.1f} min of non-fall footage). Clip-level evaluation, "
        f"{k}-fold grouped cross-validation (a clip is never in both train and test).",
        "",
        "## Clip-level comparison",
        "",
        "| Method | Precision | Recall | F1 | Accuracy | TP | FP | FN | TN |",
        "|---|---|---|---|---|---|---|---|---|",
        row("Rule-based (thresholds)", m_rules),
        row("Learned (random forest)", m_ml),
        "",
        f"False-alarm clips: rules {m_rules['fp']}/{n_neg}, learned {m_ml['fp']}/{n_neg} "
        f"non-fall clips ({no_fall_min:.1f} min total).",
        "",
        "## Learned model - window level",
        "",
        f"{n_win} windows of {2.0:.0f}s: precision {wp:.2f}, recall {wr:.2f}, F1 {wf:.2f}, ROC-AUC {auc:.2f}.",
        "",
        "## Most important features (final model)",
        "",
    ]
    lines += [f"- `{n}`: {v:.3f}" for n, v in top]
    lines += [
        "",
        "## Per-clip predictions",
        "",
        "| Clip | Truth | Length (s) | Rules | Learned | Rules correct | Learned correct |",
0%
