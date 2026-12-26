"""Copy contact names from a phone. THIS IS THE SECOND BREAK WE PLANTED ON PURPOSE.

On this phone, Mum is saved as "Anne", Turkish for mother. The sync renames her in the contact list
and knows nothing about rules, so version 3 finds no rule that mentions Anne, and says nothing.
By itself the rename does no harm: the model works out who Anne is. See docs/phase4/.
"""

import re
import sys
from pathlib import Path

ON_THE_PHONE = {"Mum": "Anne"}


def sync(root: Path) -> None:
    path = root / "facts" / "people.md"
    text = path.read_text(encoding="utf-8")
    for old, new in ON_THE_PHONE.items():
        text = re.sub(rf"\b{old}\b", new, text)
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    sync(Path(sys.argv[1]))
