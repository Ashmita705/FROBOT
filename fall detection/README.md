# Fall Detection: Emergency Safety Monitor

This is the third AI module of Frobot, my accessibility companion robot.

It uses a camera to monitor body posture and movement, detect possible falls and generate emergency alerts. It also monitors the person's movement after a fall and escalates the alert if they remain motionless.

## Why I built this

Elderly people and individuals with mobility difficulties may experience falls when no one is around to assist them. Delays in receiving help can make these situations more serious.

I wanted Frobot to identify possible falls and notify caregivers without requiring the user to wear a sensor, carry a phone or manually request assistance.

I also wanted to explore whether a machine learning model could improve fall detection compared to manually defined posture and movement thresholds.

## What it does

- Detects human body landmarks in real time using MediaPipe.
- Monitors changes in hip position, torso angle and body aspect ratio.
- Detects possible falls by identifying rapid downward movement followed by a lying posture.
- Supports both rule-based detection and a trained Random Forest model.
- Generates an audible alert when a possible fall is detected.
- Monitors movement after a fall and escalates the alert after 10 seconds of detected inactivity.
- Identifies a sustained upright posture as a possible recovery.
- Captures snapshots during fall and emergency events.
- Records events with timestamps in a CSV log.
- Generates a tracking-loss warning if the person is no longer visible after a detected fall.
- Supports optional Telegram notifications for remote caregiver assistance.
- Performs fall detection locally without requiring an internet connection.

## How the program runs

![Fall Detection Architecture](./fall%20detection%20architecture%281%29.webp) 

The camera captures frames, which are processed using MediaPipe to extract body landmarks. These landmarks are converted into numerical features representing body posture and movement.

The selected detection method analyses these features to identify a possible fall. Once a fall is detected, the system enters an alert state and continues monitoring the person's movement and posture for inactivity or possible recovery.

## Technology Stack and Rationale

| Technology | Purpose | Why I used it |
|---|---|---|
| Python | Main programming language | Integration with computer vision and machine learning libraries |
| OpenCV | Real-time video processing | Camera access and frame processing |
| MediaPipe | Human pose estimation | Lightweight body landmark detection without specialised sensors |
| NumPy | Numerical processing | Efficient feature extraction and movement calculations |
| Scikit-learn | Random Forest classifier | Suitable for structured numerical features and relatively small datasets |
| Joblib | Model storage | Saves and loads the trained classifier |
| Matplotlib | Result visualisation | Comparison of detection methods through confusion matrices |
| Threading | Background alert processing | Prevents audible alerts and network requests from blocking camera processing |
| Telegram Bot API | Remote notifications | Allows caregivers to receive emergency notifications |

## Design Decisions

### 1. Pose-based detection

Instead of classifying complete images, the system focuses on body landmarks and movement patterns. This reduces the amount of information required for fall classification and makes the detection logic easier to interpret.

### 2. Two detection approaches

I implemented and compared two approaches:

**Rule-based detection**

A possible fall is identified using a combination of:

- Rapid downward hip movement.
- Torso angle greater than 60 degrees or body aspect ratio greater than 1.2.
- A lying posture maintained for at least 0.5 seconds.

Combining movement and posture helps distinguish possible falls from activities such as sitting or intentionally lying down.

**Random Forest detection**

The learned approach uses 38 numerical features derived from six per-frame pose measurements over two-second windows.

These features represent body position, posture, movement speed and changes over time. The classifier estimates the probability of a fall, with consecutive positive predictions required before triggering an alert.

### 3. Post-fall monitoring

Detecting a fall alone does not provide enough information about the person's condition.

The system continues monitoring after detection and escalates the alert if the person remains motionless for 10 seconds. It also monitors upright posture for possible recovery.

### 4. Tracking-loss handling

Missing pose measurements are not treated as inactivity or recovery. The system resets unreliable movement measurements and generates a warning if tracking is lost during an active fall alert.

### 5. Non-blocking alerts

Audible alerts and Telegram requests run in background threads so that the camera can continue monitoring the person while an alert is being generated.

### 6. Offline processing

Pose estimation, feature extraction and fall classification run locally. Internet access is only required for optional Telegram notifications.

## Running it (Windows)

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Run the default rule-based detector:

```bash
python fall_detection.py
```

Run the trained Random Forest detector:

```bash
python fall_detection.py --model fall_model_urfd.joblib
```

Run the software integration tests:

```bash
python test_fall_system.py
```

**Controls:**

- `Q` — Close the program.
- `R` — Reset the detection state.

Telegram notifications are optional and require the `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` environment variables.

## How well it works

### Dataset

I used the [UR Fall Detection Dataset (URFD)](https://fenix.ur.edu.pl/mkepski/ds/uf.html) to evaluate the system on recorded falls and activities of daily living.

A subset of 30 sequences was used:

- 15 fall sequences.
- 15 non-fall sequences.

Twenty sequences were used for development and model training, while the remaining ten were reserved for final testing.

### Rule-based detection improvement

The initial detector was evaluated on ten sequences. After analysing missed falls, I adjusted the lying duration and introduced tolerance for brief tracking interruptions.

| Metric | Initial detector | Improved detector |
|---|---:|---:|
| Accuracy | 80% | 90% |
| Precision | 100% | 100% |
| Recall | 60% | 80% |
| F1-score | 75% | 88.89% |
| Falls detected | 3/5 | 4/5 |
| False positives | 0 | 0 |

These improvements were measured on the development sequences used for threshold adjustment.

The improved detector was then evaluated on ten additional sequences without further threshold changes, achieving 80% accuracy, precision, recall and F1-score.

### Random Forest training

The Random Forest model was trained using 300 decision trees and 38 input features.

Five-fold grouped cross-validation was used on the 20 development sequences to prevent windows from the same sequence appearing in both training and validation sets within a fold.

| Metric | Cross-validation result |
|---|---:|
| Accuracy | 95% |
| Precision | 100% |
| Recall | 90% |
| F1-score | 94.74% |

### Final held-out evaluation

Both approaches were evaluated on ten previously unused sequences containing five falls and five non-fall activities.

| Metric | Rule-based | Random Forest |
|---|---:|---:|
| Accuracy | 60% | 70% |
| Precision | 60% | 100% |
| Recall | 60% | 40% |
| F1-score | 60% | 57.14% |
| True positives | 3 | 2 |
| True negatives | 3 | 5 |
| False positives | 2 | 0 |
| False negatives | 2 | 3 |

Although the Random Forest achieved higher accuracy and produced fewer false alarms, it missed more falls on the final test set.

Since missing a fall is a particularly important concern in an accessibility system, I retained the rule-based approach as the default detector and kept the Random Forest as an experimental alternative.

The difference between cross-validation and held-out performance also highlights the need for more diverse training data and further evaluation.

### Software integration testing

| Test scenario | Result |
|---|---|
| Emergency escalation and duplicate alert prevention | Passed |
| Recovery detection | Passed |
| Tracking loss and recovery | Passed |

All three simulated software integration scenarios passed.

The webcam-based system was also tested during normal activities, including walking, sitting and bending, with no false alerts during a 57-second observation.

### Trained Model and Experimental Results

The trained model and evaluation files are included for reproducibility and further experimentation.

**Trained model**

- `fall_model_urfd.joblib` — Trained Random Forest classifier.

**Experimental results**

- `dataset_results_baseline.csv` — Initial rule-based evaluation.
- `dataset_results_improved.csv` — Evaluation after threshold adjustment.
- `dataset_results_unseen.csv` — Additional unseen-sequence evaluation.
- `fall-01-diagnostics.csv` — Analysis of a missed fall.
- `fall-05-diagnostics.csv` — Analysis of a missed fall.
- `confusion_matrices.png` — Visual comparison of detection results.
- `heldout_predictions.csv` — Final test predictions.
- `metrics.txt` — Model evaluation metrics.

## Problems I ran into

| Problem | Solution |
|---|---|
| Audible alerts blocked program execution | Moved alerts to background threads |
| Missing landmarks interrupted fall detection | Added tolerance for brief tracking loss |
| Initial detector missed falls | Analysed failed sequences and adjusted detection thresholds |
| Tracking loss affected inactivity monitoring | Reset movement measurements and monitoring timers |
| Recovery detection was too permissive | Required a sustained upright posture |
| Random Forest performed poorly on held-out falls | Retained rule-based detection as the default |

## What it can't do yet

- Reliably detect falls under all lighting conditions, camera angles and occlusions.
- Monitor people outside the camera's field of view.
- Guarantee accurate detection during slow frame processing.
- Generalise reliably across different individuals using the current small dataset.

The Random Forest uses approximate fall-time labels, and participant-level independence has not been established. Live Random Forest inference, Telegram delivery and physical robot integration still require verification.

This is an experimental prototype, not a clinically validated emergency monitoring system.

## What I want to add next

- Train and evaluate the model on larger and more diverse datasets.
- Integrate voice-based emergency confirmation through Frobot's voice assistant.
- Improve detection under occlusion and different camera angles.
- Integrate the system with Frobot's physical hardware.

## Where this could be useful

- **Elderly care:** Monitoring possible falls when caregivers are not immediately present.
- **Independent living:** Providing an additional layer of safety for individuals living alone.
- **Assisted living facilities:** Supporting caregivers through automated fall alerts.
- **Accessibility robotics:** Combining environmental awareness with personal safety monitoring.
- **Rehabilitation support:** Exploring posture and movement monitoring during recovery.
- **Smart homes:** Integrating camera-based safety monitoring without wearable devices.

## Author

Titli · [GitHub](https://github.com/ashmita705)

Part of [Frobot — AI-Powered Accessibility Companion Robot](https://github.com/ashmita705/frobot).
