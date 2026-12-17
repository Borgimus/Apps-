"""Read-only paper status. Bind only to the machine's Tailscale IPv4 address."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address, ip_network
import json
from pathlib import Path
import subprocess

ROOT = Path("/root/trader-lab")
PAGE = (Path(__file__).resolve().parents[1] / "app/stock_paper/board.htm").read_bytes()


def summary(root):
    def read(name):
        path = root / name
        return json.loads(path.read_text()) if path.is_file() else {}

    book = read("paper/ledger.json")
    return dict(
        cohort="W1",
        date=book.get("date"),
        position=book.get("position"),
        orders=book.get("orders", []),
        trader=read("trader.json"),
        scan=read("scan.json"),
        stopped=(root / "KILL_SWITCH").exists(),
        leaders=read("sweep.json").get("picks", [])[:5],
        research=[
            read(f"research/{s}.json") or dict(id=s, status="queued")
            for s in ("A6", "A4", "S3", "S1")
        ],
        v1=read("v1/capture.json"),
    )


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            data, kind = PAGE, "text/html"
        elif self.path == "/status":
            data, kind = (
                json.dumps(summary(ROOT), allow_nan=False).encode(),
                "application/json",
            )
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    addr = subprocess.check_output(["tailscale", "ip", "-4"], text=True).strip()
    if ip_address(addr) not in ip_network("100.64.0.0/10"):
        raise SystemExit("Private Tailscale address unavailable")
    ThreadingHTTPServer((addr, 8787), Handler).serve_forever()
