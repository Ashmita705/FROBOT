# Frobot - Voice Input/Output (AI-4)
# Offline English speech recognition and text-to-speech

import time
from collections import deque
import numpy as np
import webrtcvad
from intents import command_hits

SAMPLE_RATE = 16000
FRAME_MS = 30
FRAME_LEN = SAMPLE_RATE * FRAME_MS // 1000

TTS_ENABLED = True

# Common Whisper outputs during silence
HALLUCINATIONS = {
    "",
    "you",
    "thank you",
    "thanks for watching",
    "bye",
    ".",
}

ENGLISH_PROMPT = (
    "A natural English conversation with a robot named Frobot. "
    "The user may address it as Frobot or Robot. "
    "The conversation may include questions, feelings, "
    "everyday topics and navigation commands. "
    "Navigation commands include go forward, go backward, "
    "turn left, turn right, stop now and resume navigation."
)

def rms(x):
    return float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0


# Detect speech using WebRTC VAD
class Segmenter:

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
        self.vad = webrtcvad.Vad(3)
        self.start_factor = start_factor
        self.min_threshold = min_threshold
        self.threshold = min_threshold
        self.end_silence = end_silence
        self.max_seconds = max_seconds
        self.min_speech = min_speech

        self.pre = deque(maxlen=max(1, int(pre_roll / self.frame_sec)))
        self.reset()

    def reset(self):
        self.pre.clear()
        self.frames = []
        self.speaking = False
        self.silence_run = 0
        self.speech_frames = 0

    def calibrate(self, noise_rms):
        self.threshold = max(self.min_threshold, noise_rms * self.start_factor)

    def feed(self, frame):
        pcm = (np.clip(frame, -1.0, 1.0) * 32767).astype("<i2")
        is_speech = self.vad.is_speech(pcm.tobytes(), SAMPLE_RATE)

        if not self.speaking:
            if is_speech:
                self.speaking = True
                self.frames = list(self.pre) + [frame]
                self.silence_run = 0
                self.speech_frames = 1
            else:
                self.pre.append(frame)

            return None

        self.frames.append(frame)

        # Track speech and silence using VAD
        if is_speech:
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
            long_enough = self.speech_frames * self.frame_sec >= self.min_speech

            self.reset()
            return audio if long_enough else None

        return None


class Listener:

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
            compute_type="int8", cpu_threads=2, num_workers=1
        )

        self.language = "en"
        self.device = device
        self.seg = Segmenter()
        self.last_transcribe_sec = 0.0
        self.use_prompt = True

    # Adjust speech threshold according to background noise
    def calibrate(self, seconds=1.5):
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
            "-> WebRTC VAD active (mode 3)"
        )

    def transcribe(self, audio):
        t0 = time.monotonic()
        prompt = ENGLISH_PROMPT if self.use_prompt else None

        segments, _ = self.model.transcribe(
            audio.astype(np.float32),
            language="en",
            beam_size=1,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500),
            max_new_tokens=64,
            condition_on_previous_text=False,
            initial_prompt=prompt,
        )

        text = " ".join(segment.text.strip() for segment in segments).strip()
        self.last_transcribe_sec = time.monotonic() - t0

        return text

    def listen(self, timeout=None):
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
                # Timeout applies only before speech starts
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
                    print(f"[VOICE] Heard: {text!r} ({self.last_transcribe_sec:.2f}s)", flush=True)
                    normalized = text.lower().strip(" .!?")

                    if normalized in HALLUCINATIONS:
                        return None

                    # Ignore likely Whisper prompt echoes
                    if len(command_hits(text)) >= 3:
                        return None

                    return text


# Offline speech output with optional interruption

_piper_voice = None

def get_piper_voice():
    global _piper_voice

    if _piper_voice is None:
        from piper_tts import PiperVoice
        from pathlib import Path

        model = Path.home() / "frobot/voices/en_US-lessac-medium.onnx"
        _piper_voice = PiperVoice.load(model, use_cuda=False)
        print("[VOICE] Persistent Piper model loaded")

    return _piper_voice


def speak(text, interrupt_event=None):
    import subprocess
    import tempfile
    from pathlib import Path

    print(f"Frobot: {text}")

    if not TTS_ENABLED:
        return

    voice = Path.home() / "frobot/voices/en_US-lessac-medium.onnx"

    def run_interruptible(command, input_text=None):
        process = subprocess.Popen(
            command,
            stdin=subprocess.PIPE if input_text else subprocess.DEVNULL,
            text=True,
            stdout=subprocess.DEVNULL
        )

        try:
            if input_text:
                process.stdin.write(input_text)
                process.stdin.close()

            while process.poll() is None:
                if interrupt_event is not None and interrupt_event.is_set():
                    process.terminate()
                    print("[VOICE] Speech interrupted")
                    return False

                time.sleep(0.05)

            return process.returncode == 0

        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

    try:
        import sys

        if interrupt_event is not None and interrupt_event.is_set():
            return

        with tempfile.TemporaryDirectory() as folder:
            raw = str(Path(folder) / "speech.wav")
            audio = str(Path(folder) / "speech_48k.wav")

            import wave

            piper_voice = get_piper_voice()

            if interrupt_event is not None and interrupt_event.is_set():
                return

            started = time.monotonic()

            with wave.open(raw, "wb") as wav:
                piper_voice.synthesize_wav(
                    text.replace("Frobot", "Fro Bot"),
                    wav
                )

            print(f"[VOICE] Synthesis: {time.monotonic() - started:.3f}s")

            if interrupt_event is not None and interrupt_event.is_set():
                return

            if not run_interruptible([
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", raw, "-ar", "48000", "-ac", "2", audio
            ]):
                return

            run_interruptible([
                "aplay", "-q", "-D",
                "plughw:CARD=Headphones,DEV=0", audio
            ])

    except Exception as error:
        print(f"[VOICE ERROR] {error}")
