# FROBOT - AI-Powered Accessibility Companion Robot

An experimental robotic companion designed to explore
how artificial intelligence can assist elderly individuals,
people with visual impairments and children with special needs.

**Developed by Ashmita Chakraborty**

## Project Demonstration

| Video | Link |
|---|---|
| Project Highlights (3 minutes) | [Watch on YouTube](https://youtu.be/9ySfQ6H69zA) |
| Complete Technical Demonstration | [Watch on YouTube](https://youtu.be/nRwN4UyPiNE) |

## Why I Built Frobot

The idea for Frobot came from observing the everyday
challenges faced by people who require additional
assistance and companionship.

I wanted to explore whether a physical robot could combine
environmental awareness, natural interaction, emergency
response and basic movement in a single system.

I began by developing four individual AI modules on my
laptop before integrating them on a Raspberry Pi and
connecting the system to an Arduino-controlled mobile base.

## AI Modules

### 1. Object Detection - Accessibility Navigator

- Real-time object detection using YOLOv8n.
- Spoken announcements describing nearby objects.
- Directional information: left, ahead and right.
- Confidence filtering and duplicate suppression.
- Offline object detection.

### 2. Emotion Companion

- Facial expression recognition using DeepFace.
- Speech-based interaction.
- Context-aware conversational responses using Groq.
- Spoken responses through text-to-speech.

Facial expressions and vocal characteristics are used
as approximate contextual signals, not clinical
measurements of emotional states.

### 3. Fall Detection and Emergency Response

- Human pose estimation using MediaPipe.
- Rule-based fall detection.
- Experimental Random Forest classification.
- Voice-based emergency confirmation.
- Emergency stop coordination.
- Telegram notification demonstrated through simulation.

Visual fall detection remains experimental and was not
sufficiently reliable on the integrated Raspberry Pi.

### 4. Voice Assistant

- Offline English speech recognition using Faster-Whisper.
- Voice-controlled movement and navigation.
- Stop and emergency command prioritisation.
- Rejection of conflicting and negated movement commands.
- Yes, no and no-response emergency confirmation.

## Integrated System Architecture

```mermaid
flowchart TD
    CAM[Camera] --> CS[Shared Camera Service]
    CS --> OD[Object Detection]
    CS --> ED[Emotion Detection]
    CS --> FD[Fall Detection]
    MIC[Microphone] --> VA[Voice Assistant]
    OD --> IC[Integrated Controller]
    ED --> IC
    FD --> IC
    VA --> IC
    IC --> DE[Decision Engine]
    IC --> CA[Conversational AI]
    CA --> VS[Speech Output]
    IC --> VS
    VS --> SP[Speakers]
    DE --> AR[Arduino Uno]
    US[Ultrasonic Sensor] --> AR
    AR --> SV[Servo Motor]
    AR --> MD[L298N Motor Driver]
    MD --> MOT[DC Motors]
    FD -. Controlled notification test .-> TG[Telegram]
```

The Raspberry Pi handles AI inference and system
coordination, while the Arduino manages movement,
distance sensing and communication watchdog checks.

## Physical Robot

The physical prototype consists of:

- Raspberry Pi 4 with 4 GB RAM.
- Arduino Uno.
- L298N motor driver.
- Four DC motors.
- Servo-mounted ultrasonic sensor.
- USB webcam and microphone.
- External speakers.
- Separate motor and Raspberry Pi power supplies.

The robot supports forward navigation, obstacle-triggered
stopping, explicit navigation resumption and emergency
movement blocking.

Backward movement and automatic turning are intentionally
disabled because rear and side clearance cannot be
reliably verified with the current sensor configuration.

## Technical Achievements

| Experiment | Observed Result |
|---|---|
| Laptop object detection throughput | 10.6 FPS |
| Offline intent parsing tests | 22/22 passed |
| Integrated controller mock checks | 11/11 passed |
| MediaPipe pose estimation throughput | 6.37 to 8.84 FPS |
| Pose estimation throughput improvement | 38.8% |
| Whisper transcription latency | 5.75 to 2.85 seconds |
| Transcription latency reduction | 50.4% |
| Raspberry Pi automatic startup | Demonstrated |
| Obstacle-triggered motor stop | Demonstrated |
| Simulated Telegram emergency notification | Demonstrated |

These figures are preliminary development measurements,
not comprehensive or statistically controlled benchmarks.

## Technology Stack

| Area | Technologies |
|---|---|
| Programming | Python, Arduino C++ |
| Computer Vision | YOLOv8n, OpenCV, MediaPipe, DeepFace |
| Machine Learning | Random Forest, Scikit-learn |
| AI Frameworks | PyTorch, TensorFlow, Keras |
| Edge Inference | NCNN |
| Speech Recognition | Faster-Whisper, WebRTC VAD |
| Speech Synthesis | Piper TTS |
| Conversational AI | Groq API |
| Embedded Systems | Raspberry Pi, Arduino |
| Communication | USB Serial, HTTP, TCP sockets |
| Deployment | Linux, systemd, uv |
| Notifications | Telegram Bot API |

## Repository Documentation

The repository contains the individual AI modules,
their development implementations and the final
integrated Raspberry Pi software.

| Documentation | Description |
|---|---|
| [Integrated System](integrated/README.md) | Final software, architecture and deployment configuration |
| [Hardware](hardware/README.md) | Arduino firmware, pin assignments and navigation logic |
| [Development Log](DEVELOPMENT_LOG.md) | Technical challenges, solutions and engineering decisions |
| [Testing Results](TEST_RESULTS.md) | Performance measurements, functional tests and limitations |

## Challenges and Engineering Decisions

Developing Frobot involved more than running individual
AI models. Integrating the modules on resource-constrained
hardware introduced challenges involving dependency
compatibility, shared camera access, audio coordination,
processing latency and motor safety.

Some of the major engineering decisions included:

- Migrating YOLO inference from PyTorch to NCNN.
- Selecting lightweight pose and speech recognition models.
- Sharing camera input across multiple AI processes.
- Coordinating speech output and emergency priorities.
- Implementing communication watchdog checks.
- Disabling movement when clearance could not be verified.
- Configuring automatic startup through systemd.

The development log documents these challenges and
distinguishes confirmed results from unresolved issues.

## Current Project Status

Frobot is a working experimental physical prototype
with integrated AI modules, voice interaction,
basic movement and automatic software startup.

The emergency notification workflow has been demonstrated
using controlled simulation. The default integrated
launcher runs the fall module in simulation mode,
with Telegram delivery disabled.

Reliable automatic visual fall detection, unrestricted
navigation and long-duration operation remain areas
for further development.

## Future Improvements

- Improve fall detection reliability and generalisation.
- Reduce integrated speech recognition latency.
- Expand obstacle sensing and spatial awareness.
- Develop validated turning and navigation behaviour.
- Improve computational and thermal efficiency.
- Conduct structured accessibility and usability studies.
- Introduce additional hardware safety mechanisms.

## Disclaimer

Frobot is an experimental engineering prototype.
It is not a certified medical, mobility, accessibility
or emergency assistance device and should not replace
professional care or established safety systems.

## Author

Ashmita Chakraborty

B.Tech in Computer Science and Engineering

Research interests: Embodied AI, Robotics,
Human-Robot Interaction and Assistive Intelligence.

[GitHub Profile](https://github.com/ashmita705)
