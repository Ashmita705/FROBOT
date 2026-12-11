"""Small-scale URFD experiment: train on 01-10, test on 11-15."""
import csv
import re
import zipfile
from pathlib import Path
import cv2
import mediapipe as mp
import numpy as np
import joblib
from sklearn.model_selection import StratifiedGroupKFold
from features import make_windows, estimate_fall_time, POST_FALL_SEC, HIP, ANGLE, ASPECT
from detectors import RuleBasedDetector, LearnedDetector
from pose_extract import frame_features
from train_eval import make_model, clip_metrics, plot_confusions

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'results_urfd'
CACHE = OUT / 'cache'


def load(folder, prefix, i, label):
    stem = f'{prefix}-{i:02d}'
    path = ROOT / 'test_videos' / folder / (stem + '-cam0-rgb.zip')
    timing = path.parent / (stem + '-data.csv')
    cache = CACHE / (stem + '.npz')
    signature = np.array([path.stat().st_mtime_ns, path.stat().st_size,
                          timing.stat().st_mtime_ns, timing.stat().st_size], dtype=np.int64)
    if cache.exists():
        with np.load(cache) as saved:
            if np.array_equal(saved['signature'], signature):
                return dict(name=stem, label=label, ts=saved['ts'], X=saved['X'], indices=saved['indices'])
    with timing.open(newline='') as f:
        times = {int(r[0]): float(r[1])/1000 for r in csv.reader(f) if r}
    ts, rows, indices = [], [], []
    with zipfile.ZipFile(path) as z, mp.solutions.pose.Pose(min_detection_confidence=.5, min_tracking_confidence=.5) as pose:
        entries = []
        for name in z.namelist():
            m = re.search(r'-(\d+)\.png$', name, re.I)
            if m:
                entries.append((int(m.group(1)), name))
        for index, name in sorted(entries):
            t = times[index]
            if ts and t <= ts[-1]:
                raise ValueError(f'{stem}: non-increasing timestamps')
            frame = cv2.imdecode(np.frombuffer(z.read(name), np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError(f'{stem}: cannot decode {name}')
            frame = cv2.flip(frame, 1)
            h, w = frame.shape[:2]
            result = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            vec = frame_features(result.pose_landmarks.landmark, w, h) if result.pose_landmarks else None
            ts.append(t)
            indices.append(index)
            rows.append(vec if vec is not None and np.all(np.isfinite(vec)) else np.full(6, np.nan))
    if not ts:
        raise ValueError(f'{stem}: no frames')
    ts, X, indices = np.array(ts), np.array(rows), np.array(indices)
    np.savez_compressed(cache, ts=ts, X=X, indices=indices, signature=signature)
    return dict(name=stem, label=label, ts=ts, X=X, indices=indices)


def segments(c):
    start = None
    for i, row in enumerate(c['X']):
        valid = np.all(np.isfinite(row))
        gap = i > 0 and (c['ts'][i]-c['ts'][i-1] > .15 or c['indices'][i] != c['indices'][i-1]+1)
        if start is not None and (not valid or gap):
            yield c['ts'][start:i], c['X'][start:i]
            start = None
        if valid and start is None:
            start = i
    if start is not None:
        yield c['ts'][start:], c['X'][start:]


def training_windows(c):
    parts = list(segments(c))
    candidates = [estimate_fall_time(t, x) for t, x in parts]
    candidates = [(t, v) for t, v in candidates if t is not None]
    fall_time = max(candidates, key=lambda p: p[1])[0] if c['label'] and candidates else None
    fs, ys = [], []
    for t, x in parts:
        F, ends = make_windows(t, x)
        if len(F):
            fs.append(F)
            ys.append(((ends >= fall_time) & (ends <= fall_time + POST_FALL_SEC)).astype(int) if fall_time is not None else np.zeros(len(F), dtype=int))
    if not fs or (c['label'] and not any(y.any() for y in ys)):
        raise ValueError(f'{c["name"]}: no usable training windows for its class')
    c['F'], c['y'] = np.vstack(fs), np.concatenate(ys)
    print(f'{c["name"]}: {len(c["y"])} windows, {c["y"].sum()} positive, weak fall time={fall_time}', flush=True)


def predict(c, model_path):
    rule, ml = RuleBasedDetector(), LearnedDetector(str(model_path))
    r = m = False
    previous = None
    for t, row, index in zip(c['ts'], c['X'], c['indices']):
        if previous is not None:
            pt, pi = previous
            if index != pi+1 or t-pt > .2:
                rule.reset()
            if index != pi+1 or t-pt > .15:
                ml.reset()
        previous = t, index
        if not np.all(np.isfinite(row)):
            rule.missing(t)
            ml.reset()
            continue
        r = rule.update(t, row[HIP], row[ANGLE], row[ASPECT]) or r
        m = ml.update(t, row) or m
    return int(r), int(m)


def fit(clips, ids, path):
    X = np.vstack([clips[i]['F'] for i in ids])
    y = np.concatenate([clips[i]['y'] for i in ids])
    if len(np.unique(y)) != 2:
        raise ValueError('Training fold lacks both classes')
    model = make_model(42).fit(X, y)
    joblib.dump(model, path)
    return model


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    def get(start, stop):
        clips = []
        for folder, prefix, label in [('fall','fall',1), ('no_fall','adl',0)]:
            for i in range(start, stop):
                print(f'Loading {prefix}-{i:02d}...', flush=True)
                clips.append(load(folder, prefix, i, label))
        return clips
    train = get(1, 11)
    for c in train:
        training_windows(c)
    truth = np.array([c['label'] for c in train])
    ids = np.arange(len(train))
    cv_pred = np.zeros(len(train), dtype=int)
    temp = OUT / 'cv_model.joblib'
    for fold, (tr, te) in enumerate(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42).split(ids, truth, groups=ids), 1):
        fit(train, tr, temp)
        for i in te:
            _, cv_pred[i] = predict(train[i], temp)
        print(f'Fold {fold}/5 complete', flush=True)
    temp.unlink()
    print('Development CV RF:', clip_metrics(truth, cv_pred), flush=True)
    path = ROOT / 'fall_model_urfd.joblib'
    model = fit(train, ids, path)
    test = get(11, 16)
    rows = []
    for c in test:
        r, m = predict(c, path)
        rows.append(dict(sequence=c['name'], expected=c['label'], rule=r, random_forest=m, valid_frames=int(np.isfinite(c['X']).all(axis=1).sum()), frames=len(c['ts'])))
        print(rows[-1], flush=True)
    y = [r['expected'] for r in rows]
    mr = clip_metrics(y, [r['rule'] for r in rows])
    mm = clip_metrics(y, [r['random_forest'] for r in rows])
    with (OUT / 'heldout_predictions.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    plot_confusions(str(OUT), mr, mm)
    report = f'Development CV RF: {clip_metrics(truth, cv_pred)}\nHeld-out rule: {mr}\nHeld-out RF: {mm}\nTraining: 20 sequences; testing: 10 sequences. Weak fall-time labels; participant overlap unknown.\n'
    (OUT / 'metrics.txt').write_text(report, encoding='utf-8')
    print(report)
    print('Model saved:', path)


if __name__ == '__main__':
    main()
