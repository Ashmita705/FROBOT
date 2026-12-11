"""Evaluate Frobot's rule-based detector on URFD RGB image sequences."""
import csv
import re
import zipfile
from pathlib import Path
import cv2
import mediapipe as mp
import numpy as np
from detectors import RuleBasedDetector
from features import HIP, ANGLE, ASPECT
from pose_extract import frame_features

ROOT = Path(__file__).resolve().parent / 'test_videos'

def evaluate(path):
    stem = path.name.removesuffix('-cam0-rgb.zip')
    with (path.parent / (stem + '-data.csv')).open(newline='') as f:
        times = {int(r[0]): float(r[1])/1000 for r in csv.reader(f) if r}
    detector = RuleBasedDetector()
    total = valid = 0
    first_alert = None
    with zipfile.ZipFile(path) as z, mp.solutions.pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        entries = []
        for name in z.namelist():
            m = re.search(r'-(\d+)\.png$', name, re.I)
            if m:
                entries.append((int(m.group(1)), name))
        if not entries:
            raise ValueError('No PNG frames found')
        previous = None
        for index, name in sorted(entries):
            if index not in times:
                raise ValueError(f'Missing timestamp for frame {index}')
            t = times[index]
            if previous is not None and t <= previous:
                raise ValueError('Non-increasing timestamps')
            if previous is not None and (index != previous_index + 1 or t-previous > 0.2):
                detector.reset()
            previous, previous_index = t, index
            frame = cv2.imdecode(np.frombuffer(z.read(name), dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError(f'Cannot decode {name}')
            total += 1
            frame = cv2.flip(frame, 1)
            h,w = frame.shape[:2]
            result = pose.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            vec = frame_features(result.pose_landmarks.landmark,w,h) if result.pose_landmarks else None
            if vec is None or not np.all(np.isfinite(vec)):
                detector.missing(t)
                continue
            valid += 1
            if detector.update(t,vec[HIP],vec[ANGLE],vec[ASPECT]) and first_alert is None:
                first_alert = t - times[min(i for i,_ in entries)]
    return total, valid, first_alert

def main():
    rows = []
    for folder,prefix,label in [('fall','fall',1),('no_fall','adl',0)]:
        for i in range(6,11):
            path = ROOT / folder / f'{prefix}-{i:02d}-cam0-rgb.zip'
            print(f'Processing {path.name}...',flush=True)
            try:
                total,valid,alert = evaluate(path)
                pred = int(alert is not None)
                row = dict(sequence=path.name,expected=label,predicted=pred,frames=total,valid_pose_frames=valid,first_alert_sec=alert,error='')
                print(f'  Expected={label}, predicted={pred}, valid poses={valid}/{total}, first alert={alert}',flush=True)
            except Exception as e:
                row = dict(sequence=path.name,expected=label,predicted='',frames='',valid_pose_frames='',first_alert_sec='',error=str(e))
                print(f'  ERROR: {e}',flush=True)
            rows.append(row)
    out = ROOT.parent / 'dataset_results_unseen.csv'
    with out.open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    good = [r for r in rows if r['predicted'] != '']
    tp = sum(r['expected']==1 and r['predicted']==1 for r in good)
    tn = sum(r['expected']==0 and r['predicted']==0 for r in good)
    fp = sum(r['expected']==0 and r['predicted']==1 for r in good)
    fn = sum(r['expected']==1 and r['predicted']==0 for r in good)
    def ratio(a,b): return f'{a/b:.2%}' if b else 'undefined'
    print(f'\nCompleted: {len(good)}/10; errors: {10-len(good)}')
    print(f'TP={tp}, TN={tn}, FP={fp}, FN={fn}')
    print('Accuracy:',ratio(tp+tn,len(good)))
    print('Precision:',ratio(tp,tp+fp))
    print('Recall:',ratio(tp,tp+fn))
    print('F1:',ratio(2*tp,2*tp+fp+fn))
    if len(good)!=10: print('WARNING: Metrics exclude failed sequences; evaluation incomplete.')
    print('Saved:',out)

if __name__ == '__main__':
    main()
