"""Vercel Serverless Function endpoint (/api/cron) triggered daily by Vercel Cron."""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import quiz  # noqa: E402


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
