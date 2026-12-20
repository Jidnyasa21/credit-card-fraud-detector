"""Run: py app.py (Windows) or python3 app.py. No third-party packages."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit
import webbrowser

from model import evaluate

WEB = Path(__file__).resolve().parent / "web"
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}


def make_handler(report):
    report_bytes = json.dumps(report, separators=(",", ":")).encode()

    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, kind, body):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'; object-src 'none'")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/api/report":
                return self.respond(200, "application/json", report_bytes)
            if path in ASSETS:
                name, kind = ASSETS[path]
                return self.respond(200, kind, (WEB / name).read_bytes())
            return self.respond(404, "text/plain; charset=utf-8", b"Not found")

        do_HEAD = do_GET

    return Handler


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--port", type=int, default=8051)
    cli.add_argument("--no-browser", action="store_true")
    args = cli.parse_args()
    print("Training on synthetic transactions…", flush=True)
    with ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(evaluate())) as httpd:
        url = f"http://127.0.0.1:{httpd.server_port}"
        print(f"Fraud detector: {url} (Ctrl+C to stop)", flush=True)
        if not args.no_browser:
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                pass
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    main()
