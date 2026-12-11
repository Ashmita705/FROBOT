# Frobot - Intent Parsing (AI-4)
# English movement commands and emergency responses

import re

COMMANDS = {
    "stop": ["stop", "halt", "freeze"],
    "help": ["help", "emergency", "call for help"],
    "forward": ["forward", "forwards", "ahead"],
    "backward": ["backward", "backwards", "reverse"],
    "left": ["left"],
    "right": ["right"],
}

YES_WORDS = [
    "yes", "yeah", "yep", "yup", "yea",
    "fine", "okay", "ok", "alright", "good",
]

NO_WORDS = [
    "no", "nope", "nah", "help", "hurt",
    "hurts", "pain", "injured", "ambulance",
    "doctor", "emergency",
]

# Negative phrases that actually mean the person is fine
REWRITES = [
    ("no problem", "fine"),
    ("no worries", "fine"),
    ("not bad", "fine"),
    ("not hurt", "fine"),
    ("not injured", "fine"),
    ("not in pain", "fine"),
    ("no pain", "fine"),
    ("no help needed", "fine"),
    ("don't need help", "fine"),
    ("do not need help", "fine"),
    ("no need for help", "fine"),
    ("no need", "fine"),
]

NEGATION_PATTERNS = [
    r"\b(?:do not|don't|never|not)\b",
    r"\b(?:avoid|stop|don't)\s+(?:going|moving|turning)\b",
]


def normalize(text):
    text = (text or "").lower()
    text = text.replace("’", "'").replace("‘", "'")
    text = re.sub(r"[^\w\s']", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# Match whole words instead of partial matches
def contains(text, keyword):
    pattern = r"(?<![a-z0-9])" + re.escape(keyword) + r"(?![a-z0-9])"
    return re.search(pattern, text) is not None


def command_hits(text):
    t = normalize(text)
    hits = set()

    for intent, keywords in COMMANDS.items():
        if intent in {"left", "right"}:
            # Directions must be standalone or follow a movement verb
            if t == intent or re.search(
                rf"\b(?:turn|go|move|head|keep|bear)\s+(?:to\s+the\s+)?{intent}\b",
                t,
            ):
                hits.add(intent)

        elif any(contains(t, keyword) for keyword in keywords):
            hits.add(intent)

    return sorted(hits)


def has_negation(text):
    t = normalize(text)
    return any(re.search(pattern, t) for pattern in NEGATION_PATTERNS)


def parse_command(text):
    t = normalize(text)

    if not t:
        return None

    hits = command_hits(t)

    # Stop takes priority over every other command
    if "stop" in hits:
        return "stop"

    if "help" in hits:
        return "help"

    # Ignore negated movement commands
    if has_negation(t):
        return None

    movement_hits = [
        intent for intent in hits
        if intent in {"forward", "backward", "left", "right"}
    ]

    # Reject conflicting movement commands
    if len(movement_hits) == 1:
        return movement_hits[0]

    return None


# Interpret responses to "Are you okay?"
def parse_yes_no(text):
    t = normalize(text)

    if not t:
        return "unclear"

    for phrase, replacement in REWRITES:
        t = t.replace(phrase, replacement)

    # Negative responses take priority over positive ones
    if (
        contains(t, "not")
        or "n't" in t
        or any(contains(t, word) for word in NO_WORDS)
    ):
        return "no"

    if any(contains(t, word) for word in YES_WORDS):
        return "yes"

    return "unclear"
