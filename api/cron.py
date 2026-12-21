"""Vercel Python entrypoint (api.cron:handler) serving / and /api/cron."""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import quiz  # noqa: E402

INDEX_HTML_PATH = os.path.join(ROOT_DIR, "public", "index.html")


class handler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: int, html: str):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _is_authorized(self, query: dict) -> bool:
        cron_secret = os.environ.get("CRON_SECRET", "").strip()
        if not cron_secret:
            return True
        auth_header = self.headers.get("Authorization", "").strip()
        if auth_header == f"Bearer {cron_secret}":
            return True
        query_secret = (query.get("secret") or [""])[0].strip()
        return query_secret == cron_secret

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path in ("/", "/index.html"):
            if os.path.exists(INDEX_HTML_PATH):
                with open(INDEX_HTML_PATH, "r", encoding="utf-8") as f:
                    self._send_html(200, f.read())
            else:
                self._send_html(
                    200,
                    "<html><body><h1>Daily Banking Maths Quiz</h1>"
                    "<p><a href='/api/cron?preview=1&format=html'>Preview Quiz</a> | "
                    "<a href='/api/cron'>Send Quiz Email</a></p></body></html>",
                )
            return

        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        if path != "/api/cron":
            self._send_json(404, {"ok": False, "error": f"Not found: {path}"})
            return

        query = parse_qs(parsed.query)
        if not self._is_authorized(query):
            self._send_json(
                401,
                {
                    "ok": False,
                    "error": "Unauthorized. Pass Authorization: Bearer <CRON_SECRET> or ?secret=<CRON_SECRET>.",
                },
            )
            return

        preview_only = (query.get("preview") or ["0"])[0] in ("1", "true", "yes")
        output_format = (query.get("format") or ["json"])[0].lower()

        try:
            result = quiz.run_daily_quiz(send_mail=not preview_only)
            if output_format == "html":
                self._send_html(200, result["quiz_html"])
                return
            self._send_json(200, result)
        except Exception as e:
            self._send_json(
                500,
                {
                    "ok": False,
                    "error": str(e),
                },
            )
