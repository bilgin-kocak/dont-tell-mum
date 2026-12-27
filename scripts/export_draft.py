"""Write a self-contained copy of /draft to stdout. No SDK, server or network needed."""

import base64
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


def data(path: Path, mime: str) -> str:
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def page() -> str:
    html = (WEB / "draft.html").read_text(encoding="utf-8")
    # Only the two explicit links back to the public demo lead off the device.
    html = html.replace('href="/"', 'href="https://dtm-home-b5kvx.sprites.app/" rel="noreferrer"')
    html = html.replace("/magnet.svg", data(WEB / "magnet.svg", "image/svg+xml"))
    for file in ("style.css", "draft.css"):
        css = (WEB / file).read_text(encoding="utf-8")
        css = re.sub(r"url\(/(fonts/[^)]+)\)", lambda m: "url(" + data(WEB / m[1], "font/woff2") + ")", css)
        html = html.replace(f'<link rel="stylesheet" href="/{file}">', f"<style>{css}</style>")
    script = (WEB / "draft.js").read_text(encoding="utf-8")
    html = html.replace('<script defer src="/draft.js"></script>', "").replace("</body>", f"<script>{script}</script>\n</body>")
    policy = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; img-src data:; form-action 'none'; base-uri 'none'"
    html = html.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="{policy}">')
    for license_file in [ROOT / "LICENSE", *sorted((WEB / "fonts").glob("LICENSE*"))]:
        html += "\n<!--\n" + license_file.read_text(encoding="utf-8") + "\n-->\n"
    return html


if __name__ == "__main__":
    print(page())
