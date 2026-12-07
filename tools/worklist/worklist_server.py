"""Local server for the application worklist.

Serves documents/bewerbungsliste.html on http://127.0.0.1:8765/ and stores the status
and notes entered on the page in documents/bewerbungsstatus.json.
It listens on this computer only. Stop it with Ctrl+C or by closing the window.
"""
import json
import os
import sys
import threading
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# personal data lives in <repo>/documents (ignored by git); override with WORKLIST_DIR
HERE = os.environ.get("WORKLIST_DIR") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "documents"))
PAGE = os.path.join(HERE, "bewerbungsliste.html")
STATE = os.path.join(HERE, "bewerbungsstatus.json")
BACKUPS = os.path.join(HERE, "bewerbungsstatus-sicherungen")
INBOX = os.path.join(HERE, "page-inbox.jsonl")
OUTBOX = os.path.join(HERE, "page-outbox.json")
HOST, PORT = "127.0.0.1", 8765
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
MAX_BODY = 2_000_000
LOCK = threading.Lock()


def read_state() -> dict:
    try:
        with open(STATE, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_state(data: dict) -> None:
    with LOCK:
        # one backup per day of the previous version, so a mistake can be undone
        if os.path.exists(STATE):
            os.makedirs(BACKUPS, exist_ok=True)
            day = os.path.join(BACKUPS, datetime.now().strftime("%Y-%m-%d") + ".json")
            if not os.path.exists(day):
                with open(STATE, "rb") as src, open(day, "wb") as dst:
                    dst.write(src.read())
        tmp = STATE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=True)
        os.replace(tmp, STATE)


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _local_only(self) -> bool:
        # refuse requests that another website could trigger in the browser
        if self.headers.get("Host") not in ALLOWED_HOSTS:
            return False
        origin = self.headers.get("Origin")
        return origin is None or origin in {"http://" + h for h in ALLOWED_HOSTS}

    def do_GET(self) -> None:  # noqa: N802
        if not self._local_only():
            return self._send(403, b"forbidden", "text/plain")
        if self.path in ("/", "/index.html"):
            try:
                with open(PAGE, "rb") as fh:
                    return self._send(200, fh.read(), "text/html; charset=utf-8")
            except OSError:
                return self._send(404, b"bewerbungsliste.html fehlt", "text/plain; charset=utf-8")
        if self.path == "/outbox":
            try:
                with open(OUTBOX, "rb") as fh:
                    body = fh.read()
            except OSError:
                body = b"[]"
            ver = str(os.path.getmtime(PAGE)) if os.path.exists(PAGE) else "0"
            return self._send(200, json.dumps({"version": ver, "messages": json.loads(body.decode("utf-8") or "[]")}, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
        if self.path == "/state":
            return self._send(200, json.dumps(read_state(), ensure_ascii=False).encode("utf-8"),
                              "application/json; charset=utf-8")
        self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        if not self._local_only() or self.headers.get("X-Worklist") != "1" or self.path not in ("/state", "/message"):
            return self._send(403, b"forbidden", "text/plain")
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("size")
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("shape")
        except (ValueError, UnicodeDecodeError):
            return self._send(400, b"bad request", "text/plain")
        if self.path == "/message":
            text = str(data.get("text", "")).strip()[:4000]
            if not text:
                return self._send(400, b"empty", "text/plain")
            entry = {"ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "key": str(data.get("key", ""))[:200], "title": str(data.get("title", ""))[:200], "text": text}
            with LOCK:
                with open(INBOX, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            return self._send(200, b'{"ok":true}', "application/json")
        write_state(data)
        self._send(200, b'{"ok":true}', "application/json")

    def log_message(self, fmt, *args) -> None:  # keep the window quiet
        pass


def main() -> int:
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError:
        print(f"Port {PORT} ist belegt - die Bewerbungsliste laeuft vermutlich schon.")
        webbrowser.open(f"http://{HOST}:{PORT}/")
        return 0
    url = f"http://{HOST}:{PORT}/"
    print("Bewerbungsliste laeuft: " + url)
    print("Aenderungen werden gespeichert in: " + STATE)
    print("Dieses Fenster offen lassen. Beenden mit Strg+C oder Fenster schliessen.")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
