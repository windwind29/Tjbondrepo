import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json

from jbond.contracts import execute

from .calculations import analyze_treasury, dashboard_run, portfolio_run


ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
FORM_ROUTES = {"/calculate": analyze_treasury, "/dashboard-run": dashboard_run}


class DashboardHandler(BaseHTTPRequestHandler):
    def respond(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/portfolio":
            try:
                body = json.dumps(portfolio_run(), allow_nan=False).encode()
            except (ValueError, OSError, ArithmeticError) as error:
                self.respond(500, "application/json", json.dumps({"error": str(error)}).encode())
            else:
                self.respond(200, "application/json", body)
            return
        asset = ASSETS.get(path)
        if asset is None:
            self.send_error(404)
            return
        name, content_type = asset
        self.respond(200, content_type, files(__package__).joinpath(name).read_bytes())

    def do_POST(self) -> None:
        if self.path not in FORM_ROUTES and self.path != "/execute":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 131_072:
                raise ValueError("Invalid request size.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object.")
            if self.path == "/execute":
                result = execute(data.get("input"), data.get("graph"))
            else:
                if not all(isinstance(value, str) for value in data.values()):
                    raise ValueError("Expected string form values.")
                result = FORM_ROUTES[self.path](data)
            body = json.dumps(result, allow_nan=False).encode()
        except (ValueError, RuntimeError, ArithmeticError) as error:
            self.respond(400, "application/json", json.dumps({"error": str(error)}).encode())
            return
        self.respond(200, "application/json", body)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Jbond bond analytics dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    options = parser.parse_args()
    with ThreadingHTTPServer((options.host, options.port), DashboardHandler) as server:
        print(f"Jbond dashboard at http://{options.host}:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
