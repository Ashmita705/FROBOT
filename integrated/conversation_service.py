# Frobot - Conversational AI Service

import os
from groq import Groq


SYSTEM_PROMPT = """
You are Frobot, a friendly accessibility companion robot.

Your role is to provide supportive, respectful and natural
conversation for elderly people, visually impaired users
and people with special needs.

Rules:
- Keep responses warm, simple and concise.
- Respond in English.
- Prefer one to three short sentences.
- Treat facial expression labels as uncertain cues.
- Never assume how someone feels based on their face.
- Never claim to have performed physical actions.
- Never issue movement commands.
- Never claim that emergency assistance has been contacted.
- Encourage appropriate human assistance when necessary.
"""


class ConversationService:

    def __init__(self):
        self.client = None

        api_key = os.getenv("GROQ_API_KEY")

        if api_key:
            self.client = Groq(
                api_key=api_key,
                timeout=10.0,
                max_retries=0
            )

    def get_reply(self, text, emotion="unknown"):

        if self.client is None:
            return "My online conversation service is unavailable."

        try:
            response = self.client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=[
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Uncertain facial expression cue: {emotion}\n"
                            f"User message: {text}"
                        )
                    }
                ],
                max_completion_tokens=300
            )

            reply = response.choices[0].message.content

            if reply and reply.strip():
                return reply.strip()

        except Exception as error:
            print(f"[GROQ ERROR] {type(error).__name__}")

        return "I'm having trouble connecting right now."


if __name__ == "__main__":

    companion = ConversationService()

    reply = companion.get_reply(
        "I had a difficult day today.",
        "sad"
    )

    print(f"Frobot: {reply}")