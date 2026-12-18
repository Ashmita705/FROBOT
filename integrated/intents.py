
"""
Frobot - English Intent Parsing (AI-4)

parse_command(text) -> "forward" | "backward" | "left" | "right" | "stop" | "help" | None
parse_yes_no(text)  -> "yes" | "no" | "unclear"
command_hits(text)  -> list of recognized command intents

Design rules:
- Stop has highest priority.
- Help has second priority.
- Conflicting movement commands are rejected.
- Negated movement commands are rejected.
- Conversational references to directions should not activate movement.
- Emergency help requires explicit keywords.
- Negative or uncertain emergency responses never become "yes".
"""

import re


COMMANDS = {
    "stop": [
        "stop",
        "halt",
        "freeze",
    ],
    "help": [
        "help",
        "emergency",
        "call for help",
    ],
    "forward": [
        "forward",
        "forwards",
        "ahead",
    ],
    "backward": [
        "backward",
        "backwards",
        "reverse",
    ],
    "left": [
        "left",
    ],
    "right": [
        "right",
    ],
}


YES_WORDS = [
    "yes",
    "yeah",
    "yep",
    "yup",
    "yea",
    "fine",
    "okay",
    "ok",
    "alright",
    "good",
]


NO_WORDS = [
    "no",
    "nope",
    "nah",
    "help",
    "hurt",
    "hurts",
    "pain",
    "injured",
    "ambulance",
    "doctor",
    "emergency",
]


# Negative phrases that indicate the person is fine.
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


# Negation patterns for movement commands.
NEGATION_PATTERNS = [
    r"\b(?:do not|don't|never|not)\b",
    r"\b(?:avoid|stop|don't)\s+(?:going|moving|turning)\b",
]


def normalize(text):
    """Lowercase and remove punctuation while preserving contractions."""
    text = (text or "").lower()
    text = text.replace("’", "'").replace("‘", "'")

    text = re.sub(r"[^\w\s']", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def contains(text, keyword):
    """Match complete English words or phrases."""
    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(keyword)
        + r"(?![a-z0-9])"
    )

    return re.search(pattern, text) is not None


def command_hits(text):
    """Return recognized command intents, avoiding conversational direction references."""
    t = normalize(text)
    hits = set()

    for intent, keywords in COMMANDS.items():
        if intent in {"left", "right"}:
            # Accept a standalone direction or a direction with a movement verb.
            if t == intent or re.search(
                rf"\b(?:turn|go|move|head|keep|bear)\s+(?:to\s+the\s+)?{intent}\b",
                t,
            ):
                hits.add(intent)
        elif any(contains(t, keyword) for keyword in keywords):
            hits.add(intent)

    return sorted(hits)

def has_negation(text):
    """Detect explicit negation."""
    t = normalize(text)

    return any(
        re.search(pattern, t)
        for pattern in NEGATION_PATTERNS
    )


def parse_command(text):
    """
    Identify a single safe command.

    Priority:
    1. Stop
    2. Help
    3. One unambiguous movement command
    4. Otherwise None
    """

    t = normalize(text)

    if not t:
        return None

    hits = command_hits(t)

    # Stop has the highest priority.
    if "stop" in hits:
        return "stop"

    # Help has the second-highest priority.
    if "help" in hits:
        return "help"

    # Reject negated movement commands.
    if has_negation(t):
        return None

    # Only one movement intent is allowed.
    movement_hits = [
        intent for intent in hits
        if intent in {"forward", "backward", "left", "right"}
    ]

    if len(movement_hits) == 1:
        return movement_hits[0]

    return None


def parse_yes_no(text):
    """
    Interpret emergency confirmation responses.

    Returns:
        yes     - explicit positive confirmation
        no      - negative, pain or help-related response
        unclear - ambiguous or unrecognized response
    """

    t = normalize(text)

    if not t:
        return "unclear"

    # Replace known negative phrases that actually mean fine.
    for phrase, replacement in REWRITES:
        t = t.replace(phrase, replacement)

    # Explicit negative conditions take priority.
    if (
        contains(t, "not")
        or "n't" in t
        or any(contains(t, word) for word in NO_WORDS)
    ):
        return "no"

    # Positive confirmation.
    if any(contains(t, word) for word in YES_WORDS):
        return "yes"

    return "unclear"
