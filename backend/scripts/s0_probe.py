"""Spike S0: probe a deployed (or local) backend for WebSocket fitness.

Run from backend/:
    python scripts/s0_probe.py https://your-app.vercel.app            # full run, holds a socket past 300 s
    python scripts/s0_probe.py http://127.0.0.1:8000 --hold 20        # quick local check

The server must run with ENABLE_DIAGNOSTICS=true. Checks:
  1. /health over HTTP(S), timed (first call shows a cold start)
  2. /diag/request: which URL the app sees (Twilio signature validation depends on it)
  3. WebSocket connect to /diag/ws: time to open, URL seen, custom header and query passed through
  4. Round-trip latency over 20 pings
  5. Three parallel connections: do they share an instance?
  6. Hold one connection with a ping every --interval seconds until it closes or --hold is reached

Writes backend/runs/s0/<timestamp>.json (gitignored) and prints a summary.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

BACKEND = Path(__file__).resolve().parents[1]
PROBE_HEADER = "s0-probe-value"
PROBE_QUERY = "s0=1&character=elias"


def ws_url(base: str, path: str) -> str:
    parts = urlsplit(base.rstrip("/"))
    scheme = {"https": "wss", "http": "ws"}[parts.scheme]
    return urlunsplit((scheme, parts.netloc, path, PROBE_QUERY, ""))


def http_checks(base: str) -> dict:
    out: dict = {}
    with httpx.Client(timeout=30.0, follow_redirects=False) as c:
        t = time.perf_counter()
        r = c.get(f"{base}/health")
        out["health"] = {"status": r.status_code, "seconds": round(time.perf_counter() - t, 3)}
        t = time.perf_counter()
        r = c.get(f"{base}/health")
        out["health_warm_s"] = round(time.perf_counter() - t, 3)
        r = c.get(f"{base}/diag/request", headers={"x-probe-header": PROBE_HEADER})
        out["diag_request_status"] = r.status_code
        if r.status_code == 200:
            info = r.json()
            out["http_url_seen"] = info["url"]
            out["http_url_matches"] = info["url"].startswith(base.rstrip("/"))
            out["http_probe_header_passed"] = info["headers"].get("x-probe-header") == PROBE_HEADER
    return out


async def open_socket(url: str):
    t = time.perf_counter()
    ws = await connect(url, additional_headers={"x-probe-header": PROBE_HEADER}, open_timeout=30, ping_interval=None)
    opened = time.perf_counter() - t
    hello = json.loads(await asyncio.wait_for(ws.recv(), 10))
    return ws, opened, hello


async def ping(ws, n: int) -> float:
    t = time.perf_counter()
    await ws.send(json.dumps({"type": "ping", "n": n}))
    reply = json.loads(await asyncio.wait_for(ws.recv(), 10))
    assert reply.get("type") == "pong" and reply.get("n") == n, reply
    return time.perf_counter() - t


async def ws_checks(url: str, hold: float, interval: float) -> dict:
    out: dict = {"ws_url_requested": url}
    ws, opened, hello = await open_socket(url)
    out["ws_open_s"] = round(opened, 3)
    out["ws_url_seen"] = hello["url"]
    out["ws_url_matches"] = hello["url"] == url
    out["ws_probe_header_passed"] = hello["headers"].get("x-probe-header") == PROBE_HEADER
    out["ws_query_passed"] = hello["query"] == {"s0": "1", "character": "elias"}
    out["ws_headers_seen"] = hello["headers"]
    out["instance"] = hello["instance"]

    rtts = [await ping(ws, n) for n in range(20)]
    out["rtt_median_ms"] = round(statistics.median(rtts) * 1000, 1)
    out["rtt_max_ms"] = round(max(rtts) * 1000, 1)

    others = await asyncio.gather(*(open_socket(url) for _ in range(3)))
    out["parallel_instances"] = sorted({h["instance"] for _, _, h in others} | {hello["instance"]})
    for w, _, _ in others:
        await w.close()

    start = time.monotonic()
    n = 100
    out["hold_target_s"] = hold
    try:
        while time.monotonic() - start < hold:
            await asyncio.sleep(interval)
            await ping(ws, n)
            n += 1
            out["hold_last_ok_s"] = round(time.monotonic() - start, 1)
        out["hold_result"] = "still open at target"
        await ws.close()
    except (ConnectionClosed, asyncio.TimeoutError) as exc:
        out["hold_result"] = "closed by server or network"
        out["hold_closed_at_s"] = round(time.monotonic() - start, 1)
        out["hold_close_code"] = getattr(getattr(exc, "rcvd", None), "code", None)
        out["hold_close_reason"] = getattr(getattr(exc, "rcvd", None), "reason", None)
        out["hold_error"] = type(exc).__name__
    out["socket_age_at_end_s"] = round(opened + (time.monotonic() - start), 1)
    return out


def verdict(r: dict) -> list[str]:
    lines = []

    def check(ok, text):
        lines.append(f"[{'PASS' if ok else 'FAIL'}] {text}")

    check(r.get("health", {}).get("status") == 200, f"/health 200 (first {r['health']['seconds']}s, warm {r['health_warm_s']}s)")
    check(r.get("diag_request_status") == 200, "diagnostics enabled (ENABLE_DIAGNOSTICS=true)")
    if "ws_open_s" in r:
        check(True, f"WebSocket opened in {r['ws_open_s']}s")
        check(r["ws_url_matches"], f"app sees the public WebSocket URL (seen: {r['ws_url_seen']})")
        check(r["ws_probe_header_passed"], "custom handshake header reaches the app")
        check(r["ws_query_passed"], "query parameters reach the app")
        check(r["rtt_median_ms"] < 300, f"round trip median {r['rtt_median_ms']} ms, max {r['rtt_max_ms']} ms")
        lines.append(f"[INFO] parallel connections used {len(r['parallel_instances'])} instance(s)")
        held = r.get("hold_closed_at_s", r.get("hold_last_ok_s"))
        lines.append(f"[INFO] hold: {r['hold_result']} at {held}s (close code {r.get('hold_close_code')})")
    return lines


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", help="https://your-app.vercel.app or http://127.0.0.1:8000")
    ap.add_argument("--hold", type=float, default=330.0, help="seconds to hold one socket open")
    ap.add_argument("--interval", type=float, default=15.0, help="seconds between pings while holding")
    a = ap.parse_args()

    base = a.base.rstrip("/")
    result = {"base": base, "started": datetime.now().isoformat(timespec="seconds")}
    result |= http_checks(base)
    if result.get("diag_request_status") == 200:
        result |= asyncio.run(ws_checks(ws_url(base, "/diag/ws"), a.hold, a.interval))

    out_dir = BACKEND / "runs" / "s0"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print("\n".join(verdict(result)))
    print(f"\nSaved to {path}")


if __name__ == "__main__":
    main()
