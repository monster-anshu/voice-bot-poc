from typing import List

from pipecat.processors.aggregators.llm_context import LLMContextMessage


def messages_to_transcript(messages: List[LLMContextMessage]) -> str:
    """
    Convert [{role, content, message}][] into a transcript string.

    Priority:
    - Use `content` if present
    - Else use `message`
    """

    lines = []

    for msg in messages:
        role = msg.get("role", "unknown").capitalize()
        text = msg.get("content") or msg.get("message")
        role = role.capitalize()

        if not text:
            continue

        lines.append(f"{role}: {text.strip()}")

    return "\n".join(lines)
