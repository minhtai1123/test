"""Local server for the two-field web form, note saving, and receiver endpoint."""
import hmac
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")

BASE_DIR = Path(__file__).resolve().parent
NOTES_JSON = BASE_DIR / "notes.json"
NOTES_TXT = BASE_DIR / "notes.txt"
RECEIVED_JSON = BASE_DIR / "received.json"


def _read_json_list(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _write_json_list(path: Path, items: list[dict]) -> None:
    path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


class AppHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_body_json(self) -> dict | None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else None
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
    def _is_authorized(self) -> bool:
        if not ADMIN_TOKEN:
            return False
        token = self.headers.get("X-Admin-Token", "")
        return hmac.compare_digest(token, ADMIN_TOKEN)
    def do_GET(self) -> None:
        if self.path in ("/api/notes", "/api/received"):
            if not self._is_authorized():
                self._send_json(401, {"error": "Unauthorized"})
                return
            if self.path == "/api/notes":
                self._send_json(200, {"notes": _read_json_list(NOTES_JSON)})
                return
            self._send_json(200, {"items": _read_json_list(RECEIVED_JSON)})
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path not in ("/api/note", "/api/receive"):
            self._send_json(404, {"error": "Not found"})
            return

        payload = self._read_body_json()
        if not payload or "muc1" not in payload or "muc2" not in payload:
            self._send_json(400, {"error": "Missing muc1 or muc2"})
            return

        entry = {
            "muc1": str(payload.get("muc1", "")),
            "muc2": str(payload.get("muc2", "")),
            "timestamp": str(payload.get("timestamp", "")),
        }

        if self.path == "/api/note":
            notes = _read_json_list(NOTES_JSON)
            notes.insert(0, entry)
            _write_json_list(NOTES_JSON, notes[:100])
            with NOTES_TXT.open("a", encoding="utf-8") as f:
                f.write(
                    f"[{entry['timestamp']}]\n"
                    f"Mục 1: {entry['muc1']}\n"
                    f"Mục 2: {entry['muc2']}\n"
                    f"-------------------------\n"
                )
            self._send_json(200, {"ok": True})
            return

        received = _read_json_list(RECEIVED_JSON)
        received.insert(0, entry)
        _write_json_list(RECEIVED_JSON, received[:100])
        self._send_json(200, {"ok": True})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/received":
            self._send_json(404, {"error": "Not found"})
            return
        if not self._is_authorized():
            self._send_json(401, {"error": "Unauthorized"})
            return

        query = parse_qs(parsed.query)
        if "index" in query:
            try:
                idx = int(query["index"][0])
            except (ValueError, IndexError):
                self._send_json(400, {"error": "Invalid index"})
                return
            received = _read_json_list(RECEIVED_JSON)
            if 0 <= idx < len(received):
                received.pop(idx)
                _write_json_list(RECEIVED_JSON, received)
            self._send_json(200, {"ok": True, "items": received})
            return

        _write_json_list(RECEIVED_JSON, [])
        self._send_json(200, {"ok": True, "items": []})


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"Server running at http://{host}:{port}/")
    server.serve_forever()


if __name__ == "__main__":
    main()
