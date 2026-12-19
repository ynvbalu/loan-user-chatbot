"""Serve an explicit, in-memory copy of the local comparison reports on loopback."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# Keep this historical script inert in the tracked archive.
if __name__ != "__main__":
    raise ImportError("Archived benchmark scripts cannot be imported.")
if not __debug__ or Path(__file__).resolve().parent.parts[-2:] != ("var", "policy-benchmark-20261215"):
    raise SystemExit("Archived benchmark. See the archive README before use.")


PORT = 8765
HOME = Path(__file__).resolve().parent
HTML = "text/html; charset=utf-8"
FILES = {
    "/answers-v6.html": (HTML, (HOME / "answers-v6.html").read_bytes()),
    "/report.html": (HTML, (HOME / "report.html").read_bytes()),
    "/workload.html": (HTML, (HOME.parent / "workload-comparison-20261215.html").read_bytes()),
    "/results.csv": ("text/csv; charset=utf-8", (HOME / "results.csv").read_bytes()),
}

class Preview(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
            self.send_error(403)
            return
        if self.path not in FILES:
            self.send_error(404)
            return
        kind, content = FILES[self.path]
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        if self.path == "/results.csv":
            self.send_header("Content-Disposition", 'attachment; filename="results.csv"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(content)

    do_HEAD = do_GET

if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", PORT), Preview) as httpd:
        httpd.serve_forever()
