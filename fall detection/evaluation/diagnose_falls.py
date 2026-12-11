"""Inspect missed URFD sequences without changing detector settings."""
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

ROOT = Path(__file__).resolve().parent

def diagnose(number):
    stem = f'fall-{number:02d}'
    folder = ROOT / 'test_videos' / 'fall'
    with (folder / f'{stem}-data.csv').open(newline='') as f:
        times = {int(r[0]): float(r[1])/1000 for r in csv.reader(f) if r}
    d = RuleBasedDetector()
    rows = []
    previous = None
    max_speed = max_angle = max_aspect = max_hold = max_recent_hold = 0.0
    drops = []
    missing = []
    alerts = []
    with zipfile.ZipFile(folder / f'{stem}-cam0-rgb.zip') as z, mp.solutions.pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        entries = sorted((int(m.group(1)), name) for name in z.namelist() if (m := re.search(r'-(\d+)\.png$', name, re.I)))
        if not entries:
            raise ValueError('No PNG frames found')
        for index, name in entries:
            t = times[index]
            gap = previous is not None and (index != previous[0]+1 or t-previous[1]>0.2)
            if previous is not None and t <= previous[1]:
                raise ValueError('Non-increasing timestamps')
            previous = (index,t)
            if gap:
                d.reset()
            frame = cv2.imdecode(np.frombuffer(z.read(name), dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError(f'Cannot decode {name}')
            frame = cv2.flip(frame,1)
            h,w = frame.shape[:2]
            result = pose.process(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
            vec = frame_features(result.pose_landmarks.landmark,w,h) if result.pose_landmarks else None
            row = dict(frame=index,time_sec=t,valid=0,gap_reset=int(gap),hip='',angle='',aspect='',speed='',lying='',lying_sec='',recent_drop='',alert='')
            if vec is None or not np.all(np.isfinite(vec)):
                missing.append(t)
                d.reset()
            else:
                fired = d.update(t,vec[HIP],vec[ANGLE],vec[ASPECT])
                hold = t-d.lying_since if d.lying_since is not None else 0.0
                recent = d.last_drop is not None and t-d.last_drop < d.drop_window
                max_speed = max(max_speed,d.speed)
                max_angle = max(max_angle,float(vec[ANGLE]))
                max_aspect = max(max_aspect,float(vec[ASPECT]))
                max_hold = max(max_hold,hold)
                if recent:
                    max_recent_hold = max(max_recent_hold,hold)
                if d.speed > d.drop_speed:
                    drops.append(t)
                if fired:
                    alerts.append(t)
                row.update(valid=1,hip=float(vec[HIP]),angle=float(vec[ANGLE]),aspect=float(vec[ASPECT]),speed=d.speed,lying=int(d.lying),lying_sec=hold,recent_drop=int(recent),alert=int(fired))
            rows.append(row)
    out = ROOT / f'{stem}-diagnostics.csv'
    with out.open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    print(f'\n{stem}: {len(rows)-len(missing)}/{len(rows)} valid poses')
    print(f'Max hip-drop speed: {max_speed:.3f}')
    print(f'Max torso angle: {max_angle:.2f}')
    print(f'Max aspect ratio: {max_aspect:.3f}')
    print(f'Longest continuous lying: {max_hold:.3f} s')
    print(f'Longest lying with recent drop: {max_recent_hold:.3f} s')
    print('Drop timestamps:', ', '.join(f'{t:.3f}' for t in drops) or 'none')
    print('Missing pose timestamps:', ', '.join(f'{t:.3f}' for t in missing) or 'none')
    print('First alert timestamp:', alerts[0] if alerts else 'none')
    print('Saved:',out)

if __name__ == '__main__':
    for number in (1,5):
        diagnose(number)
