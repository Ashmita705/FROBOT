# Voice Assistant: Offline Voice Control

This is the fourth AI module of Frobot, my accessibility companion robot.

It listens to spoken commands, understands what the user wants the robot to do, and responds out loud. The idea is to let people control Frobot without having to use a screen, keyboard or physical buttons.

It also includes an emergency confirmation system designed to work with the fall detection module.

## Why I built this

I wanted Frobot to be accessible to elderly people, visually impaired people and children with special needs who may find traditional controls difficult to use.

I also wanted basic voice commands to work without an internet connection, especially during emergencies. Instead of depending on an online AI service, I used an offline speech recognition model with a rule-based command parser.

## What it does

- Recognizes English speech offline using Faster-Whisper
- Understands six basic commands: forward, backward, left, right, stop and help
- Responds to commands using offline text-to-speech
- Measures background noise and adjusts the speech detection threshold
- Detects when the user starts and stops speaking without requiring a button
- Gives stop commands the highest priority, followed by emergency help commands
- Rejects conflicting and negated movement commands
- Filters common unwanted transcriptions and likely recognition prompt echoes
- Supports an optional wake word, such as "Frobot" or "robot"
- Includes an "Are you okay?" confirmation system for future fall detection integration
- Records recognized commands and transcription times for evaluation
- Simulates robot actions without requiring physical hardware
- Runs on an ordinary laptop CPU without GPU acceleration

## How the program runs

![Voice Assistant Architecture](voice%20architecture.png)

The module is divided into separate Python files so that speech recognition, command parsing and robot control can be modified independently.

| **File** | **Purpose** |
| --- | --- |
| `voice_assistant.py` | Runs the main voice assistant |
| `voice_io.py` | Handles microphone input, audio processing, speech recognition and speech output |
| `intents.py` | Recognizes commands and emergency responses |
| `robot_interface.py` | Simulates robot actions and maintains the robot's state |
| `confirm.py` | Handles emergency confirmation and retries |
| `test_offline.py` | Tests command parsing, audio segmentation and prompt echo filtering |
| `evaluate_commands.py` | Evaluates spoken command recognition and transcription time |

## Technology Stack and Rationale

- **Faster-Whisper (base)** - pretrained speech recognition model that runs locally on a laptop CPU
- **SoundDevice** - captures microphone input and measures background noise
- **NumPy** - processes audio samples and calculates audio energy for speech detection
- **pyttsx3** - offline text-to-speech, so spoken responses do not require internet
- **Python regular expressions** - recognize command keywords, phrases and negations without requiring another AI model
- **Python CSV** - stores recognized commands and transcription times for evaluation

## Design Decisions

- **English-only recognition** - keeps the initial version focused on improving recognition of a limited set of commands
- **Whisper base model with INT8 computation** - balances speech recognition performance and computational requirements
- **16 kHz audio sampling rate** - matches the audio input requirements of Whisper
- **Background noise calibration** - adjusts the speech detection threshold according to the surrounding environment
- **30 ms audio frames** - allows the program to monitor audio energy in short intervals
- **0.3-second pre-roll buffer** - retains audio from just before speech detection so the beginning of a word is less likely to be missed
- **0.8-second silence threshold** - determines when the user has finished speaking
- **Stop and help command priority** - gives important commands priority over movement commands
- **Conflicting command and negation detection** - rejects ambiguous movement instructions rather than guessing what the user meant
- **Separate robot interface** - allows the voice assistant to be tested before connecting physical motors
- **Emergency confirmation retries** - gives the user another opportunity to respond if the first response is unclear
- **Silence is not a positive confirmation** - an unresponsive person may need assistance, so silence should not cancel an emergency alert
- **Disabled recognition prompt during emergency confirmation** - reduces the risk of unwanted responses being generated from the recognition prompt

## Running it (Windows)

Tested with Python 3.12.

```powershell
git clone https://github.com/ashmita705/frobot.git
cd "frobot/voice assistant"
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python voice_assistant.py
```

The Whisper model downloads itself the first time you run it. After the model is downloaded, speech recognition can run offline.

Allow microphone access and stay quiet during background noise calibration. Once Frobot says it is ready, you can start speaking commands.

| **Spoken command** | **Frobot's response** |
| --- | --- |
| Go forward | Moving forward. |
| Go backward | Moving backward. |
| Turn left | Turning left. |
| Turn right | Turning right. |
| Stop now | Stopping. |
| Help me | Calling for help now. |

These responses currently represent simulated robot actions.

Press **Ctrl+C** in the terminal to quit.

To enable wake-word detection:

```powershell
python voice_assistant.py --wake
```

To run the emergency confirmation demo:

```powershell
python voice_assistant.py --confirm-demo
```

To run the offline tests:

```powershell
python test_offline.py
```

To evaluate spoken commands in a quiet environment:

```powershell
python evaluate_commands.py --reps 1 --condition quiet --phrases
```

## How well it works

Tested on: laptop with 13th Gen Intel Core i5-1340P CPU, 16 GB RAM.

Runs on CPU only, with no GPU acceleration.

### Offline testing

| **Test** | **Result** |
| --- | --- |
| Command and response parsing | 22/22 passed |
| Audio segmentation | Passed |
| Prompt echo filtering | Passed |

All offline tests continued to pass after cleaning up the Python files.

### Live voice recognition testing

I tested six spoken commands in a quiet environment before and after adjusting the speech recognition prompt.

| **Metric** | **Initial test** | **After prompt adjustment** |
| --- | --- | --- |
| Commands correctly recognized | 4/6 | 5/6 |
| Command recognition accuracy | 66.7% | 83.3% |
| Average transcription time | 0.53 seconds | 0.72 seconds |

| **Spoken command** | **What happened after prompt adjustment** |
| --- | --- |
| Go forward | Correctly recognized |
| Go backward | Correctly recognized |
| Turn left | Correctly recognized |
| Turn right | Incorrectly transcribed and interpreted as a help command |
| Stop now | Correctly recognized |
| Help me | Correctly recognized |

The full voice assistant was also tested on the laptop, where forward and backward commands were successfully recognized and spoken responses were generated.

These results are from an initial test with one attempt per command. More testing is needed to evaluate overall recognition accuracy. The measured transcription time does not include audio recording or spoken response time.

## Problems I ran into

- **Problem:** Whisper sometimes confused movement commands. For example, "go backward" was transcribed as "forward, backward", and "turn left" was transcribed as "on left".

  **Fix:** I adjusted the speech recognition prompt to include more specific command examples. Recognition improved from 4 out of 6 commands to 5 out of 6 in the initial tests.

- **Problem:** Conflicting commands and ordinary conversational references to directions could lead to incorrect movement decisions.

  **Fix:** I used a rule-based parser that checks for conflicting directions, negations and movement verbs before accepting movement commands.

- **Problem:** Whisper can produce unwanted text during silence or repeat parts of its recognition prompt.

  **Fix:** I added filters for common unwanted transcriptions and likely prompt echoes. The recognition prompt is also disabled during emergency confirmation to reduce the risk of false positive responses.

## What it can't do yet

- It currently supports only English and a limited set of commands
- Whisper can still misinterpret short commands or generate unwanted transcriptions
- Recognition has not been extensively tested with different speakers, accents or background noise
- Robot movement and emergency alerts are currently simulated
- Emergency confirmation has not yet been independently tested or integrated with fall detection
- Performance on Raspberry Pi has not been tested yet

## What I want to add next

- [ ] Connect the robot interface to Arduino for physical movement with automatic stopping
- [ ] Integrate emergency confirmation with fall detection and caregiver notifications
- [ ] Improve command recognition and test it with different speakers and noisy environments
- [ ] Add Hindi and other language support
- [ ] Optimize and test the module on Raspberry Pi

## Where this could be useful

- Hands-free control of accessibility companion robots
- Voice-controlled assistance for visually impaired people
- Elderly care and emergency assistance
- Accessible interfaces for children with special needs
- Offline human-robot interaction

## Author

Titli · [GitHub](https://github.com/ashmita705)
