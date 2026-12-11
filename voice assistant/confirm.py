# Frobot - Emergency Confirmation (AI-4)
# Intended for integration with the fall detection module

import voice_io
from intents import parse_yes_no


def confirm_ok(listener, timeout=8.0, attempts=2):

    # Disable the command prompt to reduce false confirmations
    previous = getattr(listener, "use_prompt", True)
    listener.use_prompt = False
    heard = None

    try:
        for i in range(attempts):
            if i == 0:
                voice_io.speak("Are you okay?")
            else:
                voice_io.speak("I did not hear you. Are you okay?")

            text = listener.listen(timeout=timeout)

            if text:
                heard = text
                answer = parse_yes_no(text)

                if answer in ("yes", "no"):
                    return answer, text

    finally:
        listener.use_prompt = previous

    # Silence or unclear responses should not cancel the alarm
    return "no_response", heard
