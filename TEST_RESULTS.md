# Frobot - Testing and Performance Results

This document summarises development experiments,
performance measurements and functional testing conducted
on the laptop and Raspberry Pi prototypes.

The results represent preliminary engineering evaluations,
not comprehensive product validation.

## 1. Object Detection

### Laptop Prototype

| Parameter | Result |
|---|---|
| Model | YOLOv8n |
| Processing device | CPU |
| Supported object classes | 80 |
| Observed throughput | Approximately 10.6 FPS |
| Average processing time | Approximately 94 ms per frame |
| Confidence threshold | 0.50 |

The prototype demonstrated object recognition, directional
announcements and duplicate suppression.

### Raspberry Pi Prototype

| Parameter | Result |
|---|---|
| Model format | NCNN |
| Input resolution | 320 pixels |
| Frames evaluated | 20 |
| Frames containing a person detection | 19 |
| Observed throughput | 2.69 FPS |

The throughput measurement includes startup overhead.
The detection count is not a formal accuracy measurement.

## 2. Voice Assistant

### Offline Functional Tests

| Test | Result |
|---|---|
| Intent parsing | 22/22 passed |
| Audio segmentation | Passed |
| Echo guard | Passed |

Intent parsing tests included movement commands,
conflicting instructions, negation and conversational
references to directional words.

### Laptop Speech Recognition

| Trial | Correct commands | Accuracy | Mean transcription time |
|---|---|---|---|
| Quiet-room trial 1 | 4/6 | 66.7% | 0.53 s |
| Quiet-room trial 2 | 5/6 | 83.3% | 0.72 s |

Recognition errors included incorrectly transcribed
directions and an unintended help command.

These small trials do not establish general speech
recognition accuracy.

### Raspberry Pi Speech Recognition

| Command | Transcription time |
|---|---|
| Stop now | 2.81 s |
| Go forward | 2.49 s |
| Help me | 2.52 s |

All three commands were recognised in this standalone trial.

Mean transcription time: approximately 2.61 seconds.

Integrated recognition latency was more variable because
multiple AI processes shared the Raspberry Pi CPU.

## 3. Raspberry Pi Model Optimisation

### MediaPipe Pose Estimation

| Configuration | Frames | Valid poses | Throughput |
|---|---|---|---|
| Standard | 50 | 44 | 6.37 FPS |
| Lightweight | 50 | 46 | 8.84 FPS |

Observed throughput improvement: 38.8%.

### Whisper Model Comparison

| Model | Transcription time |
|---|---|
| Whisper base | 5.75 s |
| Whisper tiny.en | 2.85 s |

Observed transcription latency reduction: 50.4%.

### Text-to-Speech

Piper text-to-speech achieved an observed warm synthesis
time of approximately 0.316 seconds.

Synthesis time excludes other stages of the interaction,
including speech recognition and audio playback.

These measurements are preliminary development benchmarks,
not statistically controlled performance evaluations.

## 4. Fall Detection Evaluation

Recorded fall and activities-of-daily-living sequences
from the UR Fall Detection dataset were used to evaluate
rule-based and learned detection approaches.

### Initial Rule-Based Evaluation

| Metric | Initial configuration | Tuned configuration |
|---|---|---|
| True positives | 3 | 4 |
| True negatives | 5 | 5 |
| False positives | 0 | 0 |
| False negatives | 2 | 1 |
| Accuracy | 80% | 90% |
| Precision | 100% | 100% |
| Recall | 60% | 80% |
| F1 score | 75% | 88.89% |

The same small development subset was used for tuning.
These results are not independent test-set performance.

### Additional Development Sequences

The tuned rule-based detector achieved:

| Metric | Result |
|---|---|
| True positives | 4 |
| True negatives | 4 |
| False positives | 1 |
| False negatives | 1 |
| Accuracy | 80% |
| Precision | 80% |
| Recall | 80% |
| F1 score | 80% |

### Random Forest Development Evaluation

Grouped cross-validation on development sequences:

| Metric | Result |
|---|---|
| True positives | 9 |
| True negatives | 10 |
| False positives | 0 |
| False negatives | 1 |
| Accuracy | 95% |
| Precision | 100% |
| Recall | 90% |
| F1 score | 94.74% |

### Held-Out Sequence Evaluation

| Metric | Rule-based | Random Forest |
|---|---|---|
| True positives | 3 | 2 |
| True negatives | 3 | 5 |
| False positives | 2 | 0 |
| False negatives | 2 | 3 |
| Accuracy | 60% | 70% |
| Precision | 60% | 100% |
| Recall | 60% | 40% |
| F1 score | 60% | 57.14% |

The rule-based detector was retained as the default
approach because it achieved higher fall recall on
this small held-out subset.

The difference between development and held-out results
demonstrates limited generalisation.

### Raspberry Pi Fall Replay

A recorded fall sequence containing 160 frames was
evaluated on the Raspberry Pi.

| Configuration | Valid pose frames | Fall detected |
|---|---|---|
| Lightweight pose model | 123/160 | No |
| Standard pose model | 117/160 | No |

Visual fall detection was not sufficiently reliable
in the integrated Raspberry Pi environment.

No successful automatic visual fall detection claim
is made for the final physical demonstration.

## 5. Integrated Controller Testing

The controller passed 11/11 planned mock checks.

The checks covered:

- Safe startup.
- Movement gating based on monitoring availability.
- Navigation command handling.
- Forward movement command handling.
- Missing acknowledgement handling.
- Monitoring loss and recovery.
- Emergency command prioritisation.
- Blocking movement during an emergency.

Mock testing verifies selected software behaviours.
It does not establish physical robot safety.

## 6. Physical Hardware Testing

| Test | Observed result |
|---|---|
| Arduino serial communication | Successful |
| Forward navigation | Demonstrated |
| Voice-triggered stop | Demonstrated |
| Ultrasonic obstacle stop | Demonstrated |
| Remain stopped after obstacle removal | Demonstrated |
| Explicit navigation resumption | Demonstrated |
| Emergency stop command | Acknowledged |
| Movement request during emergency | Blocked |
| Communication watchdog | Stop message observed |

Initial motor tests were performed with the wheels raised.

Autonomous turning and individual motor performance
were not comprehensively validated.

## 7. Emergency Response Testing

| Scenario | Observed behaviour |
|---|---|
| User responds yes | Confirmation returned |
| User responds no | Emergency response returned |
| User does not respond | No-response emergency path |
| Telegram test message | Successfully received |
| Simulated emergency notification | Successfully demonstrated |

The three confirmation paths were tested separately.

The Telegram demonstration used a controlled emergency
simulation rather than a successfully detected visual fall.

The default integrated launcher runs the fall module
in simulation mode, which disables Telegram delivery.

A separate controlled test was used to demonstrate
confirmation and Telegram notification.

## 8. Automatic Startup and Stability

| Test | Result |
|---|---|
| systemd service startup | Successful |
| Automatic startup after reboot | Successful |
| Short-duration integrated execution | Successful |
| Two-minute stability check | Completed |
| Long-duration thermal stability | Not established |

Concurrent processing produced Raspberry Pi temperatures
in the approximate range of 72 to 79 degrees Celsius
during development observations.

These observations were not collected under a controlled
thermal benchmarking procedure.

## 9. Emotion Companion Evaluation

Facial expression recognition, speech input, AI-generated
responses and spoken output were demonstrated during
development.

No formal emotion classification accuracy or user study
was conducted.

Facial expressions and vocal characteristics are treated
as approximate contextual signals rather than reliable
measurements of a person's emotional state.

## 10. Demonstration Videos

[Project Highlights](https://youtu.be/9ySfQ6H69zA)

[Complete Technical Demonstration](https://youtu.be/nRwN4UyPiNE)

## Conclusion

Frobot demonstrates the integration of computer vision,
speech recognition, conversational AI, embedded computing
and microcontroller-based movement control.

The results establish preliminary prototype functionality
and identify important areas for future improvement,
particularly visual fall detection, speech recognition
reliability and computational efficiency.

Frobot is an experimental engineering prototype, not a
certified medical or emergency assistance device.

Developed by Ashmita Chakraborty.
