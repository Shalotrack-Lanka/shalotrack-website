#!/usr/bin/env python3
"""Local server that behaves like production for clean URLs: /pricing -> pricing.html, unknown -> 404.html,
and /api/prices answered like the Worker does.

It also sends the Content-Security-Policy from _headers, so the tests fail (as console errors) on anything
the live policy would block, such as an inline style. upgrade-insecure-requests is left out: it only means
something on https and would break this plain-http server."""
import http.server, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5500
_m = re.search(r"^\s*Content-Security-Policy:\s*(.+)$", open(os.path.join(ROOT, "_headers")).read(), re.M)
CSP = "; ".join(d.strip() for d in _m.group(1).split(";") if d.strip() and d.strip() != "upgrade-insecure-requests") if _m else None


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def send_head(self):
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        if path == "/api/prices":
            # Stand-in for the Worker (worker/index.js): the same shape, with today's built-in prices.
            import io, json
            body = json.dumps({"currency": "LKR", "plans": {
                "OneYear": {"months": 12, "priceLkr": 2999, "warrantyMonths": 12},
                "TwoYears": {"months": 24, "priceLkr": 5499, "warrantyMonths": 24},
                "ThreeYears": {"months": 36, "priceLkr": 7999, "warrantyMonths": 36}}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return io.BytesIO(body)
        if path != "/" and "." not in os.path.basename(path):
            cand = os.path.join(ROOT, path.lstrip("/") + ".html")
            if os.path.isfile(cand):
                self.path = path + ".html"
        full = self.translate_path(self.path.split("?", 1)[0])
        if not os.path.exists(full):
            self.send_response(404)
            body = open(os.path.join(ROOT, "404.html"), "rb").read()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            import io
            return io.BytesIO(body)
        return super().send_head()

    def end_headers(self):
        if CSP:
            self.send_header("Content-Security-Policy", CSP)
        super().end_headers()

    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
