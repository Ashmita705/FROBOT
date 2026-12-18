# Frobot - Hardware and Motor Control

The physical Frobot prototype uses a Raspberry Pi as its
AI processing unit and an Arduino as its movement controller.

Separating AI processing from motor control allows the
Arduino to independently stop the motors when communication
with the Raspberry Pi is lost.

## Hardware Components

| Component | Purpose |
|---|---|
| Raspberry Pi 4 (4 GB) | AI processing and system coordination |
| 32 GB microSD card | Operating system and software storage |
| Arduino Uno | Motor and sensor control |
| L298N motor driver | DC motor control |
| Four DC motors | Robot movement |
| HC-SR04 ultrasonic sensor | Obstacle distance measurement |
| Servo motor | Ultrasonic sensor positioning |
| Lenovo FHD USB webcam | Visual input and microphone |
| Zebronics Pluto 2.0 speakers | Audio feedback |
| 7.4V Li-ion battery pack | Motor power supply |
| Power bank | Raspberry Pi power supply |

## Hardware Architecture

```mermaid
flowchart TD
    CAM[USB Webcam and Microphone] --> PI[Raspberry Pi 4]
    PI --> SP[Speakers]
    PI <-->|USB Serial - 115200 baud| AR[Arduino Uno]
    AR --> MD[L298N Motor Driver]
    MD --> LM[Left Motor Pair]
    MD --> RM[Right Motor Pair]
    AR --> SV[Servo Motor]
    US[Ultrasonic Sensor] <--> AR
    BAT[Motor Battery] --> MD
    PB[Power Bank] --> PI
```

## Arduino Pin Configuration

| Component | Arduino Pin |
|---|---|
| L298N ENA | D3 |
| L298N IN1 | D4 |
| L298N IN2 | D5 |
| L298N IN3 | D6 |
| L298N IN4 | D7 |
| L298N ENB | D11 |
| Ultrasonic TRIG | D8 |
| Ultrasonic ECHO | D9 |
| Servo signal | D10 |

These are the signal connections defined in the firmware.
Power connections are not represented in this pin table.

## Serial Communication Protocol

The Raspberry Pi communicates with the Arduino through
USB serial at 115200 baud.

| Command | Function |
|---|---|
| A | Start forward navigation with obstacle monitoring |
| F | Time-limited forward movement |
| B | Backward movement - disabled |
| L | Left turn - disabled |
| R | Right turn - disabled |
| S | Stop movement |
| E | Activate emergency stop |
| C | Clear emergency state while remaining stopped |
| H | Communication heartbeat |

Backward movement and turning are intentionally disabled
because the front-facing ultrasonic sensor cannot reliably
verify rear and side clearance.

## Navigation Logic

```mermaid
flowchart TD
    START[Receive navigation command] --> CHECK{Heartbeat valid and no emergency?}
    CHECK -->|No| STOP[Motors stopped]
    CHECK -->|Yes| DIST{Distance greater than 25 cm?}
    DIST -->|Yes| MOVE[Move forward]
    MOVE --> CHECK
    DIST -->|No or unknown| HALT[Stop motors]
    HALT --> RIGHT[Scan right at 20 degrees]
    RIGHT --> LEFT[Scan left at 160 degrees]
    LEFT --> CENTER[Return sensor to 90 degrees]
    CENTER --> REPORT[Report distances to Raspberry Pi]
    REPORT --> PAUSE[Pause navigation]
    PAUSE --> WAIT[Wait for new command]
```

The robot reports possible directions after detecting an
obstacle but does not automatically turn.

## Firmware Parameters

| Parameter | Value |
|---|---|
| Motor PWM | 180 out of 255 |
| Obstacle threshold | 25 cm |
| Heartbeat timeout | 1000 ms |
| Manual movement timeout | 700 ms |
| Sensor measurement interval | 60 ms |
| Ultrasonic echo timeout | 30 ms |
| Initial servo settling time | 300 ms |
| Side scan settling time | 450 ms |

## Safety Mechanisms

- Motors remain stopped during startup.
- Movement requires an active communication heartbeat.
- Loss of communication triggers a watchdog stop.
- Missing ultrasonic echoes are treated as unknown clearance.
- Emergency stop remains latched until explicitly cleared.
- Clearing an emergency does not automatically restart movement.
- Manual forward movement is time-limited.
- Unverified backward and turning commands are blocked.
- Obstacle detection pauses navigation instead of attempting
  an untested autonomous turn.

## Firmware

The Arduino sketch is located at:

frobot_integrated/frobot_integrated.ino

The firmware uses the Arduino Servo library.

## Testing

The prototype was tested for forward movement, voice-triggered
stopping, obstacle-triggered stopping, navigation resumption
and emergency command handling.

Initial movement tests were conducted with the wheels raised.

These tests demonstrate prototype functionality under
controlled conditions, not certified operational safety.

## Limitations

- A single ultrasonic sensor cannot detect every obstacle.
- Rear and side clearance are not continuously monitored.
- Autonomous turning has not been validated.
- Motor PWM does not represent a calibrated physical speed.
- Software stopping mechanisms are not a substitute for
  a physical emergency power cutoff.

Frobot remains an experimental engineering prototype.

Developed by Ashmita Chakraborty.
