
"""
Frobot - English Voice Input/Output (AI-4)

Segmenter : Energy-based speech detector
Listener  : Microphone -> Segmenter -> faster-whisper -> English text
speak()   : Offline text-to-speech (pyttsx3)

Features:
- Offline English speech recognition
- Background noise calibration
- Pre-roll and hysteresis speech segmentation
- Whisper hallucination filtering
- Command echo filtering
- Offline text-to-speech
"""

import time
from collections import deque

import numpy as np

from intents import command_hits

SAMPLE_RATE = 16000
FRAME_MS = 30
FRAME_LEN = SAMPLE_RATE * FRAME_MS // 1000

TTS_ENABLED = True

# Common Whisper hallucinations on silence
HALLUCINATIONS = {
    "",
    "you",
    "thank you",
    "thanks for watching",
    "bye",
    ".",
}

# English-only recognition prompt
ENGLISH_PROMPT = (
    "A voice-controlled robot assistant. "
    "Commands include: go forward, go backward, turn left, "
    "turn right, stop now, help me. "
    "Emergency responses include: yes, no, I am fine, I need help."
)


def rms(x):
    """Calculate root mean square audio energy."""
    return float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0


class Segmenter:
    """Cuts audio frames into utterances using loudness."""

    def __init__(
        self,
        frame_ms=FRAME_MS,
        start_factor=3.0,
        min_threshold=0.012,
        end_silence=0.8,
        max_seconds=8.0,
        pre_roll=0.3,
        min_speech=0.25,
    ):
        self.frame_sec = frame_ms / 1000.0
        self.start_factor = start_factor
        self.min_threshold = min_threshold
        self.threshold = min_threshold
        self.end_silence = end_silence
        self.max_seconds = max_seconds
        self.min_speech = min_speech

        self.pre = deque(
            maxlen=max(1, int(pre_roll / self.frame_sec))
        )

        self.reset()

    def reset(self):
        self.pre.clear()
        self.frames = []
        self.speaking = False
        self.silence_run = 0
        self.speech_frames = 0

    def calibrate(self, noise_rms):
        """Set speech threshold based on background noise."""
        self.threshold = max(
            self.min_threshold,
            noise_rms * self.start_factor
        )

    def feed(self, frame):
        """
        Feed one audio frame.

        Returns:
            Completed utterance as numpy array, or None.
        """
        level = rms(frame)

        if not self.speaking:
            if level >= self.threshold:
                self.speaking = True
                self.frames = list(self.pre) + [frame]
                self.silence_run = 0
                self.speech_frames = 1
            else:
                self.pre.append(frame)

            return None

        self.frames.append(frame)

        # Hysteresis: lower threshold while speech is active
        if level >= self.threshold * 0.6:
            self.silence_run = 0
            self.speech_frames += 1
        else:
            self.silence_run += 1

        duration = len(self.frames) * self.frame_sec

        if (
            self.silence_run * self.frame_sec >= self.end_silence
            or duration >= self.max_seconds
        ):
            audio = np.concatenate(self.frames)

            long_enough = (
                self.speech_frames * self.frame_sec >= self.min_speech
            )

            self.reset()

            return audio if long_enough else None

        return None


class Listener:
    """Microphone listener using faster-whisper English transcription."""

    def __init__(self, model_size="base", device=None):
        import sounddevice as sd
        from faster_whisper import WhisperModel

        self.sd = sd

        print(
            f"Loading Whisper '{model_size}' "
            "(the first run downloads the model)..."
        )

        self.model = WhisperModel(
            model_size,
            device="cpu",
            compute_type="int8"
        )

        # English-only recognition
        self.language = "en"

        self.device = device
        self.seg = Segmenter()
        self.last_transcribe_sec = 0.0

        self.use_prompt = True

    def calibrate(self, seconds=1.5):
        """Measure background noise before listening."""
        print("Calibrating background noise - please stay quiet...")

        audio = self.sd.rec(
            int(seconds * SAMPLE_RATE),
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            device=self.device,
        )

        self.sd.wait()

        noise = rms(audio[:, 0])
        self.seg.calibrate(noise)

        print(
            f"Noise level {noise:.4f} "
            f"-> speech threshold {self.seg.threshold:.4f}"
        )

    def transcribe(self, audio):
        """Convert audio into English text using Whisper."""
        t0 = time.monotonic()

        prompt = ENGLISH_PROMPT if self.use_prompt else None

        segments, _ = self.model.transcribe(
            audio.astype(np.float32),
            language="en",
            beam_size=1,
            vad_filter=False,
            condition_on_previous_text=False,
            initial_prompt=prompt,
        )

        text = " ".join(
            segment.text.strip() for segment in segments
        ).strip()

        self.last_transcribe_sec = time.monotonic() - t0

        return text

    def listen(self, timeout=None):
        """
        Wait for one spoken utterance.

        Timeout only limits how long we wait for speech to START.
        Once speech starts, the complete utterance is captured,
        up to Segmenter.max_seconds.

        Returns:
            Recognized text, or None.
        """
        self.seg.reset()
        start = time.monotonic()

        with self.sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=FRAME_LEN,
            device=self.device,
        ) as stream:

            while True:

                if (
                    timeout is not None
                    and not self.seg.speaking
                    and time.monotonic() - start > timeout
                ):
                    return None

                data, overflowed = stream.read(FRAME_LEN)

                if overflowed:
                    print("(Warning: microphone input overflow)")

                audio = self.seg.feed(data[:, 0].copy())

                if audio is not None:
                    text = self.transcribe(audio)

                    normalized = text.lower().strip(" .!?")

                    if normalized in HALLUCINATIONS:
                        return None

                    # Reject likely Whisper prompt echo
                    if len(command_hits(text)) >= 3:
                        return None

                    return text


def speak(text):
    """
    Speak using offline pyttsx3 TTS.

    Falls back to printing if TTS is unavailable.
    """
    print(f"Frobot: {text}")

    if not TTS_ENABLED:
        return

    try:
        import pyttsx3

        engine = pyttsx3.init()
        engine.setProperty("rate", 170)

        engine.say(text)
        engine.runAndWait()
        engine.stop()

    except Exception as e:
        print(f"(text-to-speech unavailable: {e})")
