# Frobot - Integrated AI System

This folder contains the integrated Raspberry Pi software
used in the physical Frobot prototype.

The four AI modules were initially developed separately.
The main challenge during integration was getting them to
work together on limited hardware while sharing the camera,
microphone, speakers and robot controller.

## System Architecture

```mermaid
flowchart TD
    CAM[USB Webcam] --> CS[Shared Camera Service]
    CS --> OD[Object Detection]
    CS --> ED[Emotion Detection]
    CS --> FD[Fall Detection]

    MIC[Microphone] --> VS[Voice Service]
    VS --> IC[Integrated Controller]

    OD --> IC
    ED --> IC
    FD --> IC

    IC --> DE[Decision Engine]
    IC --> CON[Conversation Service]
    CON --> LLM[Groq API]

    IC --> VS
    VS --> TTS[Piper TTS]
    TTS --> SP[Speakers]

    IC --> AR[Arduino Serial Interface]
    AR <--> MCU[Arduino]
    MCU --> MOT[Motor Driver and Motors]
    US[Ultrasonic Sensor] --> MCU

    FD --> TG[Telegram Emergency Notification]
```

## How the modules work together

### Object Detection

YOLOv8n identifies everyday objects and estimates their
direction relative to the camera. The model was exported
to NCNN to support inference on the Raspberry Pi.

Object announcements are rate-limited to avoid repetitive
speech and reduce unnecessary processing.

### Emotion Detection

DeepFace analyses facial expressions from the shared
camera feed. This information provides additional context
for conversational responses.

Facial expressions are treated as estimates rather than
definitive measurements of a person's emotional state.

### Fall Detection

MediaPipe extracts body landmarks. A rule-based detector
uses changes in body position and orientation to identify
potential falls.

The emergency workflow stops movement and asks the user
whether they are okay. Telegram notifications can be sent
when configured.

Automatic visual fall detection remains experimental.
The integrated demonstration uses a controlled simulation
of the emergency response workflow.

### Voice Assistant

Faster-Whisper performs offline speech recognition.
Piper generates speech locally, while Groq provides
conversational responses when internet access is available.

Movement, stop and emergency commands are handled
separately from general conversation.

## Source Files

| File | Responsibility |
|---|---|
| main.py | Starts and monitors the integrated processes |
| camera_service.py | Shared camera server |
| camera_client.py | Retrieves frames from the camera server |
| integrated_controller.py | Coordinates modules and robot behaviour |
| decision_engine.py | Decision and command priority logic |
| controller_bridge.py | Communication between modules and controller |
| object_detector.py | YOLOv8n object inference |
| object_service.py | Object detection processing loop |
| emotion_detector.py | Facial expression analysis |
| emotion_service.py | Emotion detection processing loop |
| fall_integrated.py | Fall monitoring and emergency workflow |
| detectors.py | Rule-based and optional learned fall detectors |
| pose_extract.py | MediaPipe landmark extraction |
| features.py | Fall detection feature extraction |
| voice_service.py | Voice interaction and speech coordination |
| voice_io.py | Audio capture, recognition and synthesis |
| intents.py | Spoken command interpretation |
| confirm.py | Emergency response confirmation |
| conversation_service.py | Conversational AI integration |
| arduino_interface.py | Serial communication with Arduino |

## Development Environment

- Raspberry Pi 4
- 64-bit Raspberry Pi OS
- Python 3.12.16
- Arduino connected through USB serial
- USB webcam and microphone
- External speakers
- FFmpeg and ALSA audio utilities

The Python dependencies are listed in requirements.txt.

environment-pi.txt records the 145 installed packages
from the actual development environment.

The environment snapshot includes an NVIDIA package
reported as incompatible with the Raspberry Pi platform.
The prototype uses CPU-based inference.

The curated requirements file has not yet been validated
through a fresh installation on another Raspberry Pi.

## Model Files

Model weights are not included in this repository.

The deployment expects the following resources:

- YOLOv8n NCNN model in yolov8n_ncnn_model/
- Faster-Whisper tiny.en speech recognition model
- Piper en_US-lessac-medium voice model and JSON configuration
  in /home/pi/frobot/voices/
- DeepFace and MediaPipe model resources

See setup/model-inventory.txt for additional details.

## Configuration

The original deployment uses /home/pi/frobot as its
working directory.

The Arduino serial port is /dev/ttyUSB0.
Audio output uses plughw:CARD=Headphones,DEV=0.

These settings may need adjustment on other devices.

API credentials are stored outside the source code in
/home/pi/.frobot.env.

A configuration template is provided in setup/.env.example.

Never commit actual API keys, Telegram bot tokens or
personal chat identifiers to GitHub.

## Running the System

After configuring the hardware, Python environment,
model files and credentials:

```bash
cd ~/frobot
venv/bin/python -u main.py
```

Keep the motor power disconnected during initial software
and configuration checks.

## Automatic Startup

The systemd service used on the Raspberry Pi is included
in setup/frobot.service.

The service launches the integrated software automatically
when the Raspberry Pi boots.

Useful service commands:

```bash
sudo systemctl start frobot.service
sudo systemctl stop frobot.service
sudo systemctl status frobot.service
journalctl -u frobot.service -n 50
```

The service configuration assumes the original deployment
paths and must be reviewed before installation elsewhere.

## Safety and Limitations

- Stop and emergency commands receive priority.
- Ultrasonic obstacle detection can pause movement.
- Movement requires an explicit resume command after
  certain stop conditions.
- Object detection does not guarantee a clear or safe path.
- Speech recognition can misinterpret commands.
- Fall detection can miss events or produce false alerts.
- Concurrent AI processing introduces latency and
  computational limitations.
- Conversational AI and Telegram notifications require
  internet access.

Frobot is an experimental engineering prototype, not a
certified medical, mobility or emergency assistance device.

## Demonstration

[Project Highlights](https://youtu.be/9ySfQ6H69zA)

[Complete Technical Demonstration](https://youtu.be/nRwN4UyPiNE)

Developed by Ashmita Chakraborty.
