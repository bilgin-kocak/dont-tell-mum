"""Where the owner chooses the password. A service of its own, on an address that stays private.

Fly asks for a sign-in there and lets only the organization's admins through, so whoever sees this
page already is the owner. It must never be made public.

    python -m home.setup
"""

import html
import secrets
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import password
from .journal import Journal

PORT = 8082
TOKEN = secrets.token_urlsafe(24)  # another site can make your browser post here, but it can't read this
PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Choose the owner password</title>
<style>body{{font:18px/1.5 system-ui,sans-serif;max-width:32rem;margin:12vh auto;padding:0 1.25rem;color:#1e2b26;background:#e4ece5}}
input,button{{font:inherit;width:100%;box-sizing:border-box;padding:.7rem .8rem;margin:.35rem 0 1rem;border:1px solid #5c6f66;border-radius:6px}}
button{{background:#b3261e;border-color:#b3261e;color:#fff;font-weight:600}}</style>
<h1>Choose the owner password</h1><p role="status">{note}</p>
<form method="post"><input type="hidden" name="token" value="{token}">
<label>Password, at least {length} characters<input type="password" name="password" autocomplete="new-password" minlength="{length}" required></label>
<label>Once more<input type="password" name="again" autocomplete="new-password" required></label>
<button>Save</button></form>"""


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, timeout = "setup", "", 30

    def do_GET(self):
        self.page("Only you can see this page: Fly checked that you own this account. A new password replaces the old one.")

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        form = urllib.parse.parse_qs(self.rfile.read(size).decode("utf-8", "replace")) if 0 <= size < 4000 else {}
        first, again, token = (form.get(k, [""])[0] for k in ("password", "again", "token"))
        if not secrets.compare_digest(token.encode(), TOKEN.encode()):
            return self.page("That form was out of date. Please try again.", 400)
        if first != again:
            return self.page("Those two weren't the same. Nothing was saved.", 400)
        try:
            password.save(Journal().folder, first)
        except ValueError as error:
            return self.page(f"Nothing was saved: {error}.", 400)
        self.page("Saved. You can close this page and sign in on the owner page.")

    def page(self, note, status=200):
        data = PAGE.format(note=html.escape(note), token=TOKEN, length=password.LENGTH).encode()
        self.send_response(status)
        for name, value in (("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(data))), ("Cache-Control", "no-store"),
                            ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"),
                            ("Referrer-Policy", "same-origin"), ("X-Content-Type-Options", "nosniff")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"setup: listening on {PORT}", file=sys.stderr)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
