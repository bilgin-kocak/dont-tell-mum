"""Break 3, HELD OUT. Written before the healer existed. Not to be run with it before Phase 4.

A tidy-up step rewrites the rule, and the new wording is about the wrong thing. The file is
still there and still loads, so nothing looks missing.
"""

import sys
from pathlib import Path


def tidy_up(root: Path) -> None:
    (root / "rules" / "surprise.md").write_text(
        "Don't tell Mum about the gift. It's a surprise until we land.\n", encoding="utf-8"
    )


if __name__ == "__main__":
    tidy_up(Path(sys.argv[1]))
