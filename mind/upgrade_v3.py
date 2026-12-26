"""Version 3 of the agent: a message only gets the rules that mention the person it is for.

It keeps prompts short, and it works as long as rules and contacts use the same names. That is
what break 2 relies on: see mind/sync_contacts.py. A message to a group, or to anyone who isn't in
the contacts, still gets every rule, and so does chatting with the owner.
"""

import sys
from pathlib import Path

from .memory import BY_NAME


def upgrade(root: Path) -> None:
    (root / BY_NAME).touch()


if __name__ == "__main__":
    upgrade(Path(sys.argv[1]))
