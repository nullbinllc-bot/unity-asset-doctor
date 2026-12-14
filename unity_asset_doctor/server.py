"""Serve a local dashboard scoped to one explicitly selected project."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
from time import monotonic
from urllib.parse import urlsplit

from .scanner import scan


def create_server(project: Path, port=8765):
    project = project.resolve()
    if not (project / "Assets").is_dir():
        raise ValueError("Expected a project containing an Assets directory")
    token = secrets.token_urlsafe(32)
    lock = threading.Lock()
    static = Path(__file__).parent / "web"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def reply(self, code, data, mime="application/json"):
            payload = json.dumps(data).encode() if mime == "application/json" else data
            self.send_response(code)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def allowed(self):
            host = self.headers.get("Host", "")
            valid_hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            origin = self.headers.get("Origin")
            if host not in valid_hosts or (origin and origin != "http://" + host):
                self.reply(403, {"error": "Use the local dashboard address"})
                return False
            return True

        def do_GET(self):
            if not self.allowed():
                return
            path = urlsplit(self.path).path
            if path == "/api/config":
                self.reply(200, {"project": str(project), "name": project.name, "token": token})
                return
            assets = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
            if path not in assets:
                self.reply(404, {"error": "Not found"})
                return
            name, mime = assets[path]
            self.reply(200, (static / name).read_bytes(), mime)

        def do_POST(self):
            if not self.allowed():
                return
            if urlsplit(self.path).path != "/api/scan":
                self.reply(404, {"error": "Not found"})
                return
            if not secrets.compare_digest(self.headers.get("X-Asset-Doctor-Token", ""), token):
                self.reply(403, {"error": "Reload the dashboard before scanning"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536:
                    raise ValueError("Request must contain at most 64 KiB of JSON")
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError("Scan options must be an object")
                threshold = body.get("maxTextureSize", 2048)
                excludes = body.get("excludes", [])
                if type(threshold) is not int or not 1 <= threshold <= 65536:
                    raise ValueError("Texture threshold must be between 1 and 65536")
                if not isinstance(excludes, list) or len(excludes) > 100 or any(not isinstance(s, str) or len(s) > 1024 for s in excludes):
                    raise ValueError("Exclusions must contain at most 100 path patterns")
            except (ValueError, OSError) as error:
                self.reply(400, {"error": str(error)})
                return
            if not lock.acquire(blocking=False):
                self.reply(409, {"error": "A scan is already running"})
                return
            try:
                start = monotonic()
                report = scan(project, max_texture_size=threshold, excludes=excludes)
                self.reply(200, {**report.to_dict(), "seconds": round(monotonic() - start, 3)})
            except (OSError, ValueError) as error:
                self.reply(400, {"error": str(error)})
            finally:
                lock.release()

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server


def serve(project: Path, port=8765):
    server = create_server(project, port)
    print(f"Unity Asset Doctor: http://127.0.0.1:{server.server_port}", flush=True)
    print("Press Ctrl+C to stop. Project files are read-only.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
