# Frobot - Development and Troubleshooting Log

This document records the technical challenges encountered
while developing Frobot, from individual AI modules to an
integrated physical robot.

## 1. Voice Assistant Development

### Virtual Environment Configuration

Problem:
PowerShell could not locate or activate the Python
virtual environment.

Resolution:
Navigated to the correct project directory and adjusted
the PowerShell execution policy for the session.

Status: Resolved.

### Incorrect Command Recognition

Problem:
Conversational phrases containing directional words
could incorrectly trigger movement commands.

Resolution:
Refined intent parsing to reject conversational references,
conflicting commands and negated movement instructions.

Verification:
All 22 offline command parsing tests passed.

### Speech Recognition Errors

Problem:
Some spoken commands were incorrectly transcribed
during quiet-room testing.

Resolution:
Refined command matching, English-language recognition
and command priority handling.

Verification:
Recognition improved from 4/6 to 5/6 commands across
two small test runs.

Limitation:
These trials do not establish general recognition accuracy.

## 2. Hardware Development

### Motor Power Supply

Problem:
The initial AA battery configuration failed to drive
the motors reliably.

Resolution:
Moved to a 7.4V Li-ion motor power supply.

Verification:
Forward movement was subsequently demonstrated.

The exact electrical cause of the initial failure
was not independently measured.

### Arduino Upload and Communication

Problem:
Arduino firmware upload and serial communication
errors occurred during development.

Resolution:
Reviewed board selection, serial port configuration
and communication settings.

Verification:
The final firmware communicated with the Raspberry Pi
at 115200 baud.

## 3. Raspberry Pi Migration

### Python Compatibility

Problem:
The Raspberry Pi operating system's default Python
version presented compatibility challenges with
the required AI libraries.

Resolution:
Created a separate Python 3.12 environment using uv
and selected compatible package versions.

Verification:
The integrated AI processes launched successfully.

### Object Detection Runtime Failure

Problem:
PyTorch-based YOLO inference encountered an illegal
instruction error on the Raspberry Pi.

Resolution:
Exported YOLOv8n to NCNN and used the exported model
for CPU inference.

Verification:
Live camera inference completed successfully.

The underlying cause of the illegal instruction
was not conclusively established.

### Audio Library Compatibility

Problem:
Audio-processing dependency installation encountered
compatibility issues.

Resolution:
Selected a compatible PyAV version and configured
the speech recognition environment.

Status: Working in the development environment.

## 4. Computational Optimisation

### Pose Estimation

Problem:
Pose estimation competed with other AI modules
for limited Raspberry Pi processing resources.

Resolution:
Evaluated MediaPipe model complexity settings.

Observed throughput:
- Standard configuration: 6.37 FPS
- Lightweight configuration: 8.84 FPS

This represents approximately 38.8 percent higher
throughput in the recorded trials.

### Speech Recognition Latency

Problem:
The Whisper base model introduced noticeable
transcription delays on the Raspberry Pi.

Resolution:
Switched to Faster-Whisper tiny.en with CPU INT8
inference.

Observed transcription times:
- Base model: 5.75 seconds
- Tiny model: 2.85 seconds

The recorded comparison showed approximately
50.4 percent lower transcription latency.

Recognition quality and latency still vary with
audio conditions and concurrent processing.

### Repetitive Object Announcements

Problem:
Frequent object inference and announcements consumed
processing resources and interrupted interaction.

Resolution:
Introduced inference cooldowns, announcement intervals
and duplicate suppression.

Status: Implemented.

## 5. Integrated System Development

### Shared Camera Access

Problem:
Multiple AI modules required access to the same webcam.

Resolution:
Introduced a shared camera service and separate camera
clients for object, emotion and fall detection.

Status: Integrated successfully.

### Competing Audio Requests

Problem:
Multiple modules could request speech output while
the voice assistant was listening or responding.

Resolution:
Centralised speech coordination and introduced
announcement expiry, duplicate suppression and
emergency prioritisation.

Limitation:
Emergency speech cannot interrupt every stage of
audio capture and transcription immediately.

### Background Process Execution

Problem:
Keyboard-dependent operations caused errors when
running without an interactive terminal.

Resolution:
Disabled keyboard controls in background mode.

Verification:
The integrated system launched through systemd.

### Temporary Camera Interruption

Problem:
A failed camera read caused the fall detection
process to exit, stopping the integrated system.

Resolution:
Modified the fall monitoring loop to retry failed
camera reads and reset tracking state appropriately.

Verification:
Subsequent startup and short-duration stability
checks completed successfully.

Recovery from another actual camera interruption
was not independently verified.

## 6. Navigation and Safety

### Unverified Turning Clearance

Problem:
A front-facing ultrasonic sensor could not reliably
establish safe rear and side clearance.

Resolution:
Disabled backward movement and automatic turning.
Implemented obstacle scanning followed by a stopped state.

Verification:
Obstacle-triggered stopping and explicit navigation
resumption were demonstrated.

### Communication Loss

Problem:
Loss of communication between the Raspberry Pi
and Arduino could leave movement uncontrolled.

Resolution:
Implemented an Arduino heartbeat watchdog with
a one-second timeout.

Status:
Watchdog stop messages were observed during testing.

### Emergency Command Handling

Problem:
Movement commands needed to be prevented during
an active emergency.

Resolution:
Implemented emergency command prioritisation and
latched emergency states.

Verification:
Emergency stop acknowledgement and blocked
movement requests were observed.

## 7. Fall Detection and Emergency Response

### Visual Fall Detection Reliability

Problem:
Fall detection performance varied with pose visibility,
frame processing speed and body orientation.

Approach:
Evaluated rule-based and learned detection approaches
using recorded fall and daily activity sequences.

Limitation:
Visual fall detection did not achieve sufficiently
reliable performance on the integrated Raspberry Pi.

Decision:
Demonstrated the emergency response workflow using
a controlled simulation instead of claiming reliable
automatic fall detection.

### Emergency Confirmation

Problem:
A person experiencing a fall may be unable to respond
to a spoken confirmation prompt.

Resolution:
Implemented separate responses for yes, no and
no response, treating silence as a potential emergency.

Verification:
The three response paths were tested separately.

### Telegram Notification

Problem:
Emergency notifications needed to reach an external
recipient.

Resolution:
Integrated Telegram messaging and stored credentials
outside the source code.

Verification:
A notification was successfully received during
controlled testing.

Automatic visual fall detection and external emergency
notification have not been validated as a complete,
reliable real-world safety system.

## 8. Deployment and Thermal Constraints

Problem:
Concurrent AI processing produced noticeable latency
and elevated Raspberry Pi temperatures.

Approach:
Used lightweight models, inference cooldowns and
CPU-based inference configurations.

Limitation:
Long-duration thermal stability has not been established.

The final software was configured for automatic startup
using systemd.

## 9. Environment Reproducibility

The final Raspberry Pi environment contains 145 installed
Python packages.

A dependency check reported one incompatible NVIDIA
package. The working environment was preserved rather
than introducing untested changes before documentation.

A curated requirements file and the original package
snapshot are provided in the integrated folder.

A clean installation on another Raspberry Pi has
not yet been verified.

## Key Engineering Lessons

- Hardware limitations influence AI model selection.
- Independent AI modules require careful coordination
  when integrated into a physical system.
- Recognition accuracy and response latency must both
  be considered in human-robot interaction.
- Safety-critical decisions should not depend solely
  on AI predictions.
- Experimental results must be distinguished from
  validated real-world functionality.

Developed by Ashmita Chakraborty.
