"""Software-only integration tests for Frobot AI-3."""
import sys
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
import numpy as np
import fall_detection as app


def run_case(name, sequence, expected, expected_beeps):
    events, beeps, notifications = [], [], []
    frames = iter(sequence)
    current = [None]
    cap = MagicMock()
    cap.isOpened.return_value = True
    def read():
        current[0] = next(frames, None)
        return current[0] is not None, np.zeros((480, 640, 3), dtype=np.uint8)
    cap.read.side_effect = read
    pose = MagicMock()
    pose.__enter__.return_value = pose
    def process(_):
        return SimpleNamespace(pose_landmarks=None if current[0][1] is None else SimpleNamespace(landmark=[]))
    pose.process.side_effect = process
    def features(*args):
        _, hip, angle, aspect = current[0]
        vec = np.zeros(6)
        vec[app.HIP], vec[app.ANGLE], vec[app.ASPECT] = hip, angle, aspect
        return vec
    with patch.object(sys, 'argv', ['fall_detection.py']), \
         patch.object(app.cv2, 'VideoCapture', return_value=cap), \
         patch.object(app.mp_pose, 'Pose', return_value=pose), \
         patch.object(app.mp_draw, 'draw_landmarks'), \
         patch.object(app, 'frame_features', side_effect=features), \
         patch.object(app, 'landmark_motion', return_value=(0.0, [])), \
         patch.object(app.time, 'monotonic', side_effect=lambda: current[0][0]), \
         patch.object(app.cv2, 'imshow'), \
         patch.object(app.cv2, 'waitKey', return_value=-1), \
         patch.object(app.cv2, 'destroyAllWindows'), \
         patch.object(app, 'save_snapshot', return_value='simulated.jpg'), \
         patch.object(app, 'beep', side_effect=lambda n=1: beeps.append(n)), \
         patch.object(app, 'send_telegram', side_effect=lambda *args: notifications.append(args)), \
         patch.object(app, 'log_event', side_effect=lambda event, detail='': events.append((event, current[0][0] if current[0] else None))):
        app.main()
    actual = [e for e,t in events if e not in ('START','STOP')]
    print(f'{name}: {actual}; beep requests: {beeps}')
    assert actual == expected, (name, actual, expected)
    assert beeps == expected_beeps, (name, beeps, expected_beeps)
    assert len(notifications) == len(expected), (name, notifications)
    print('PASS')
    return dict(events)

# 0.1-second simulated frames; rapid hip drop at 0.3s.
fall = [(round(i/10,1), .4 if i<3 else .7, 5 if i<3 else 80, .4 if i<3 else 1.5) for i in range(21)]
lying = lambda start,end: [(i/10,.7,80,1.5) for i in range(start,end)]
upright = lambda start,end: [(i/10,.4,5,.4) for i in range(start,end)]
missing = lambda start,end: [(i/10,None,None,None) for i in range(start,end)]
if __name__ == '__main__':
    events = run_case('Escalation and duplicate prevention', fall+lying(21,251), ['FALL','NO_MOVEMENT'], [1,3])
    # EMA first falls below .005 on frame 24 (t=2.3); timer then needs 10 seconds.
    assert 12.3 <= events['NO_MOVEMENT'] <= 12.4, events
    events = run_case('Recovery', fall+upright(21,51), ['FALL','RECOVERED'], [1])
    assert 4.1 <= events['RECOVERED'] <= 4.2, events
    run_case('Tracking loss and recovery', fall+missing(21,151)+upright(151,181), ['FALL','TRACKING_LOST','RECOVERED'], [1])
    print('All 3 software integration scenarios passed.')
