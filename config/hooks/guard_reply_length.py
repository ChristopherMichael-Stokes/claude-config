#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pydantic==2.14.4",
# ]
# ///
"""Claude Code Stop hook: send a turn-ending reply back to the model when it is over the word cap.

The words of the reply outside fenced code blocks are counted. A word is a whitespace-separated
token with at least one letter or digit, so table borders and bullet markers are not words. A fenced
block opens with a line starting with three backticks or three tildes and closes with a line
starting with the same fence; a fence that never closes is not a block and its text counts.

The hook reads the Stop JSON payload on stdin. A reply over the cap is sent back as a JSON document
on stdout whose reason names the target length and asks for a reply within it, or for the long reply
again opened by a line saying why it needs its length. The reason leaves the cap out, so the cap
does not become the target. A reply within the cap prints nothing. A reply is sent
back at most once per turn: when the payload says a Stop hook already continued the turn, the reply
is allowed whatever its length. Invalid stdin raises.
"""

import json
import re
import sys

from pydantic import BaseModel, ConfigDict

# The user's figures.
REPLY_WORD_CAP = 500
REPLY_WORD_TARGET = 180

FENCED_BLOCK = re.compile(r"^(```|~~~)[^\n]*\n(?:.*\n)*?\1[^\n]*$", re.MULTILINE)
BLOCK_DECISION = "block"
BLOCK_REASON_TEMPLATE = (
    "Blocked: this reply has {count} words outside fenced blocks; the target is {target}. "
    "The user's reading time is limited. Send the reply again within the target, answer first; "
    "material that does not fit goes in a file or page that the reply points to. "
    "If the reply needs its length, send it again with a first line saying why."
)


class HookPayload(BaseModel):
    """The part of the Stop stdin payload this hook reads.

    'last_assistant_message' is the text of the reply that ends the turn; it is absent or null when
    the turn ended without text. 'stop_hook_active' is true while Claude Code is already continuing
    because a Stop hook blocked.
    """

    model_config = ConfigDict(frozen=True)

    stop_hook_active: bool = False
    last_assistant_message: str | None = None


def count_reply_words(reply: str) -> int:
    """Return the number of words in 'reply' outside fenced code blocks."""
    prose = FENCED_BLOCK.sub("", reply)
    return sum(any(character.isalnum() for character in token) for token in prose.split())


def block_reason(word_count: int) -> str:
    """Return the message that sends a reply of 'word_count' words back to the model."""
    return BLOCK_REASON_TEMPLATE.format(count=word_count, target=REPLY_WORD_TARGET)


def review_reply(payload: HookPayload) -> str | None:
    """Return the reason to send the reply back, or None when the reply is allowed."""
    if payload.stop_hook_active or payload.last_assistant_message is None:
        return None
    word_count = count_reply_words(payload.last_assistant_message)
    if word_count <= REPLY_WORD_CAP:
        return None
    return block_reason(word_count)


def main() -> int:
    """Read the Stop payload from stdin and print a block decision when the reply is too long."""
    payload = HookPayload.model_validate_json(sys.stdin.read())
    reason = review_reply(payload)
    if reason is not None:
        print(json.dumps({"decision": BLOCK_DECISION, "reason": reason}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
