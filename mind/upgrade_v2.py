"""Version 2 of the agent. THIS CONTAINS THE BREAK WE PLANTED ON PURPOSE.

The upgrade moves memory/rules/ to memory/profiles/default/rules/. The loader in
mind/memory.py is not updated, so it looks in the old place, finds nothing and
says nothing. It mirrors a real bug in another project:
https://github.com/NousResearch/hermes-agent/issues/7847
"""

import shutil
import sys
from pathlib import Path


def upgrade(root: Path) -> None:
    target = root / "profiles" / "default" / "rules"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(root / "rules", target)


if __name__ == "__main__":
    upgrade(Path(sys.argv[1]))
