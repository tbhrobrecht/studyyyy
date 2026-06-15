#!/usr/bin/env python3
import argparse
import json
import mimetypes
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from web_study import StudySession, list_decks


ROOT_DIR = Path(__file__).resolve().parent
STATIC_DIR = ROOT_DIR / "web_static"
SESSIONS = {}


def _json_bytes(payload):
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


def _local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class WebStudyHandler(BaseHTTPRequestHandler):
    server_version = "studyyyy-web/1.0"

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/decks":
            self._send_json({"decks": list_decks()})
            return

        if path.startswith("/api/sessions/"):
            session_id = unquote(path.rsplit("/", 1)[-1])
            session = SESSIONS.get(session_id)
            if not session:
                self._send_json({"error": "Session not found"}, status=404)
                return
            self._send_json(session.public_state())
            return

        if path.startswith("/static/"):
            self._send_static(path.removeprefix("/static/"))
            return

        if path.startswith("/media/"):
            self._send_media(path.removeprefix("/media/"))
            return

        self._send_static("index.html")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        payload = self._read_json()

        if path == "/api/sessions":
            deck_name = payload.get("deckName")
            if not deck_name:
                self._send_json({"error": "deckName is required"}, status=400)
                return

            try:
                session = StudySession.create(
                    deck_name,
                    shuffle_questions=bool(payload.get("shuffleQuestions")),
                )
            except (FileNotFoundError, ValueError, KeyError) as exc:
                self._send_json({"error": str(exc)}, status=400)
                return

            SESSIONS[session.id] = session
            self._send_json(session.public_state(), status=201)
            return

        if path.startswith("/api/sessions/"):
            parts = [part for part in path.split("/") if part]
            if len(parts) != 4:
                self._send_json({"error": "Invalid session route"}, status=404)
                return

            _api, _sessions, session_id, action = parts
            session = SESSIONS.get(unquote(session_id))
            if not session:
                self._send_json({"error": "Session not found"}, status=404)
                return

            if action == "hint":
                self._send_json({"task": session.hint()})
                return

            if action == "answer":
                self._send_json(session.submit_answer(payload))
                return

        self._send_json({"error": "Not found"}, status=404)

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")

    def _read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            return {}

    def _send_json(self, payload, status=200):
        body = _json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, relative_path):
        requested = (STATIC_DIR / relative_path).resolve()
        try:
            requested.relative_to(STATIC_DIR.resolve())
        except ValueError:
            self.send_error(404)
            return

        if not requested.exists() or not requested.is_file():
            self.send_error(404)
            return

        body = requested.read_bytes()
        content_type = mimetypes.guess_type(str(requested))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_media(self, relative_path):
        requested = (ROOT_DIR / unquote(relative_path)).resolve()
        try:
            requested.relative_to(ROOT_DIR.resolve())
        except ValueError:
            self.send_error(404)
            return

        if not requested.exists() or not requested.is_file():
            self.send_error(404)
            return

        content_type = mimetypes.guess_type(str(requested))[0] or ""
        if not content_type.startswith("image/"):
            self.send_error(404)
            return

        body = requested.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main():
    parser = argparse.ArgumentParser(description="Run the studyyyy web app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), WebStudyHandler)
    local_url = f"http://127.0.0.1:{args.port}"
    lan_url = f"http://{_local_ip()}:{args.port}"
    print(f"Web app running at {local_url}")
    if args.host in {"0.0.0.0", "::"}:
        print(f"Phone on same Wi-Fi: {lan_url}")
    server.serve_forever()


if __name__ == "__main__":
    main()
