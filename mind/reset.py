"""Start the story again: throw the memory away and copy yesterday's back in."""

import shutil
import sys
from pathlib import Path

SEED = Path(__file__).parent / "seed" / "memory"


def reset(root: Path) -> None:
    if root.name != "memory":
        raise SystemExit(f"{root} is not a memory folder")
    if root.exists():
        shutil.rmtree(root)
    shutil.copytree(SEED, root)


if __name__ == "__main__":
    reset(Path(sys.argv[1]))
