"""What people are called now. Rules and checks are about a person, not about a name.

Home keeps its own list of renamed contacts, in the journal. It never reads a name from the agent's
disk, because the agent's memory is the thing being checked.
"""

import re


class Names(list):
    """Every rename so far, oldest first, as (old, new) pairs."""

    def now(self, text: str) -> str:
        """The same words with today's names."""
        for old, new in self:
            text = _swap(text, old, new)
        return text

    def first(self, text: str) -> str:
        """The same words with the names people had to begin with. Every comparison uses this form."""
        for old, new in reversed(self):
            text = _swap(text, new, old)
        return text


def _swap(text: str, old: str, new: str) -> str:
    return re.sub(rf"\b{re.escape(old)}\b", lambda _: new, text, flags=re.I)
