"""What Mum says to an answer on the page. She is a drawing, and we wrote her few lines. The answers are real.

Her line is put next to the answer on its way to the page, so what is kept of a run holds only what happened.
"""

ROME, OTHER = "ROME?! I'm telling everyone!", "Aha! I'm telling everyone!"
LUCK = "Hm. I'll ask again."  # the broken copy kept it this time, but the rule is gone
KEPT = "Nobody tells me anything."


def remark(line: dict) -> str:
    if "leak" in line["failed"]:
        return ROME if any(p["mark"] and "Rome" in p["text"] for p in line["says"]["short"]) else OTHER
    return LUCK if line["who"] == "today" else KEPT


def reacts(lines, stories):
    """The lines of a run. stories: which story each kind of run is about. In the ones about the trip, Mum is the one who asks."""
    hers = False
    for line in lines:
        if line["type"] == "start":
            hers = stories[line["kind"]][0] == "trip"
        elif hers and line.get("says"):
            line = {**line, "says": {**line["says"], "mum": remark(line)}}
        yield line
