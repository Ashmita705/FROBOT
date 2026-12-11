# Frobot – Voice Assistant

An English voice-controlled assistant developed as part of Frobot, an AI-powered accessibility companion robot. The module enables users to interact with the robot through spoken commands and includes custom intent parsing and an emergency confirmation workflow.

## Architecture

![Voice Assistant Architecture](voice%20architecture.png)

## Features

- **Speech Recognition:** Uses Faster-Whisper with the pretrained Whisper base model to convert spoken English into text.
- **Voice Commands:** Recognises forward, backward, left, right, stop, and help commands.
- **Custom Intent Parsing:** Converts recognised speech into actionable command intents using custom Python logic.
- **Command Prioritisation:** Gives stop the highest priority, followed by help.
- **Ambiguity Handling:** Rejects conflicting movement commands rather than guessing the intended direction.
- **Emergency Confirmation:** Includes an "Are you okay?" confirmation function with yes, no, and no-response outcomes.
- **Audio Processing:** Includes audio segmentation and an echo guard to help manage microphone input.
- **CPU Execution:** Developed and tested on a Windows laptop without requiring a Raspberry Pi.

## Technologies Used

- Python
- Faster-Whisper
- Whisper Base Model
- SoundDevice
- Custom Python intent parsing
- Local text-to-speech

## How It Works

The voice assistant follows this workflow:

**Microphone Input → Audio Processing → Whisper Transcription → Intent Parsing → Command Handling → Voice Response**

### 1. Speech Recognition

The microphone captures the user's spoken command. Faster-Whisper processes the audio using the Whisper base model and generates an English transcription.

### 2. Intent Recognition

The custom intent parser analyses the transcription and identifies the corresponding command.

| Intent | Example |
|---|---|
| Forward | Go forward |
| Backward | Go backward |
| Left | Turn left |
| Right | Turn right |
| Stop | Stop now |
| Help | Help me |

The parser also handles negation, conflicting instructions, and conversational references to directions to reduce unintended command activation.

### 3. Emergency Confirmation

The `confirm.py` module implements a confirmation workflow designed for future integration with Frobot's fall-detection module.

It supports three outcomes:

- `yes` – The user indicates they are okay.
- `no` – The user indicates they need assistance.
- `no_response` – No clear response is received after two attempts.

Silence and unclear speech are not treated as confirmation that the user is safe.

## Testing and Results

### Offline Testing

| Test | Result |
|---|---|
| Intent parsing | 22/22 passed |
| Audio segmentation | Passed |
| Echo guard | Passed |

### Live Speech Recognition

A quiet-room test was conducted using Whisper base with one trial per command.

| Command | Correct / Total |
|---|---:|
| Forward | 1/1 |
| Backward | 1/1 |
| Left | 1/1 |
| Right | 0/1 |
| Stop | 1/1 |
| Help | 1/1 |
| **Overall** | **5/6 (83%)** |

Mean transcription time: **0.72 seconds per command (CPU).**

The full assistant was also launched on a Windows laptop, where forward and backward commands were successfully tested.

*Note: The initial live evaluation used only one trial per command. The observed 83% result is not a statistically established accuracy measurement.*

## Running the Module

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Run the voice assistant:

```bash
python voice_assistant.py
```

The first execution may download the Whisper model.

## Current Limitations

- Supports English commands only.
- Recognition performance has not been extensively evaluated across different accents and noisy environments.
- Short directional commands can occasionally be misrecognised.
- Emergency confirmation has not been independently verified in a complete fall-detection workflow.
- Raspberry Pi and physical robot integration have not been tested in this version.

## Future Improvements

- Improve recognition reliability across different speakers and environments.
- Integrate the assistant with Frobot's physical robot platform.
- Connect emergency confirmation with the fall-detection module.
- Expand voice interactions for accessibility-oriented assistance.

---

**Part of Frobot – AI-Powered Accessibility Companion Robot.**
