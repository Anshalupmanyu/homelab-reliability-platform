#!/usr/bin/env python3
"""Continuous load generator for HRP API (default: http://127.0.0.1:8000)."""

import argparse
import time
import urllib.request
import json


def send_job(base_url: str, task: str, duration: int) -> None:
    req = urllib.request.Request(
        f"{base_url}/jobs",
        data=json.dumps({"task": task, "duration": duration}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        print(resp.status, resp.read().decode())


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate steady load against HRP API.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--interval", type=float, default=1.0, help="Seconds between requests")
    parser.add_argument("--count", type=int, default=0, help="0 = run forever")
    args = parser.parse_args()

    sent = 0
    while args.count == 0 or sent < args.count:
        try:
            send_job(args.url, "compute", 1)
        except Exception as exc:
            print(f"Request failed: {exc}")
        sent += 1
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
