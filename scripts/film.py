"""Join the frames of scripts/film.js, the voice and the captions into one video.

    python -m scripts.film FOLDER VOICE.mp3 SCRIPT.json OUT.mp4

FOLDER holds frames.txt and film.json, which says when each line of the script starts. Every line is cut out of the voice
and put there, and its words light up in the caption as they are said. Needs ffmpeg with libass, and fonttools with brotli.

The voice file isn't in the repo: a clean recording of somebody's voice is easy to misuse.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

WIDE, HIGH, PICTURE = 1920, 1080, 930  # the captions have the strip under the picture
FONTS = Path(__file__).parent.parent / "web" / "fonts"
BEFORE, AFTER = 0.08, 0.16  # a little air around each line, so that no word is clipped


def clock(seconds: float) -> str:
    whole = max(0, round(seconds * 100))
    return f"{whole // 360000}:{whole // 6000 % 60:02}:{whole // 100 % 60:02}.{whole % 100:02}"


def captions(lines: list, starts: dict) -> str:
    """Subtitles in the ASS format. Words not said yet are dimmer."""
    out = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {WIDE}", f"PlayResY: {HIGH}", "WrapStyle: 2", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Say,Vollkorn,142,&H00FBFEFF,&H0023281B,&H0023281B,-1,1,0,0,2,30,30,3,1", "", "[Events]", "Format: Layer, Start, End, Style, Text"]
    for n, line in enumerate(lines):
        move = starts[line["id"]] - line["start"]
        pieces = line["captions"]
        over = starts[lines[n + 1]["id"]] if n + 1 < len(lines) else line["end"] + move + 0.4
        for i, piece in enumerate(pieces):
            until = pieces[i + 1][0]["start"] + move if i + 1 < len(pieces) else min(over, line["end"] + move + 0.9)
            for j, word in enumerate(piece):
                begin, stop = word["start"] + move, piece[j + 1]["start"] + move if j + 1 < len(piece) else until
                said, rest = " ".join(w["text"] for w in piece[:j + 1]), " ".join(w["text"] for w in piece[j + 1:])
                out.append(f"Dialogue: 0,{clock(begin)},{clock(stop)},Say,{said}{{\\alpha&H90&}} {rest}".rstrip())
    return "\n".join(out) + "\n"


def sound(lines: list, starts: dict) -> str:
    """An ffmpeg filter that cuts every line out of the voice and puts it where the film wants it."""
    parts = []
    for n, line in enumerate(lines):
        begin, stop = max(0, line["start"] - BEFORE), line["end"] + AFTER
        late = round((starts[line["id"]] - (line["start"] - begin)) * 1000)
        cut = "" if late >= 0 else f"atrim=start={-late / 1000},asetpts=PTS-STARTPTS,"
        parts.append(f"[1:a]atrim={begin:.3f}:{stop:.3f},asetpts=PTS-STARTPTS,{cut}afade=t=in:d=0.02,afade=t=out:st={stop - begin - 0.06:.3f}:d=0.06,adelay={max(0, late)}[v{n}]")
    return ";".join(parts) + ";" + "".join(f"[v{n}]" for n in range(len(lines))) + f"amix=inputs={len(lines)}:normalize=0:duration=longest,loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000,aformat=channel_layouts=stereo,apad[a]"


def main(folder: str, voice: str, script: str, out: str) -> None:
    from fontTools.ttLib import TTFont
    lines, film = json.loads(Path(script).read_text())["lines"], json.loads((Path(folder) / "film.json").read_text())
    with tempfile.TemporaryDirectory() as work:
        font = TTFont(FONTS / "vollkorn-latin-700-normal.woff2")
        font.flavor = None
        for record in font["name"].names:  # so that libass finds it under this name
            if record.nameID in (1, 16):
                record.string = "Vollkorn"
        font.save(f"{work}/vollkorn.ttf")
        Path(f"{work}/say.ass").write_text(captions(lines, film["starts"]), encoding="utf-8")
        picture = (f"[0:v]fps=30,scale={WIDE}:{PICTURE}:flags=lanczos:out_range=tv,pad={WIDE}:{HIGH}:0:0:color=0x1b2823,"
                   f"ass={work}/say.ass:fontsdir={work},format=yuv420p[v]")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", f"{folder}/frames.txt", "-i", voice,
                        "-filter_complex", f"{picture};{sound(lines, film['starts'])}", "-map", "[v]", "-map", "[a]", "-t", f"{film['seconds']:.3f}",
                        "-color_range", "tv", "-c:v", "libx264", "-crf", "22", "-preset", "slow", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
