"""Send a mix of requests to slo-api so the dashboards and the alert have data.

Usage: python scripts/traffic.py [--url http://localhost:8000] [--seconds 120] [--error-ratio 0.1]
Only the Python standard library is used: nothing to install.
"""

import argparse
import json
import random
import time
import urllib.error
import urllib.request

RISK = {
    "name": "bad deploy",
    "ttd_minutes": 5,
    "ttr_minutes": 30,
    "frequency_per_year": 12,
    "users_affected_percent": 50,
}


def call(url: str, method: str = "GET", body: dict | None = None) -> int:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status
    except urllib.error.HTTPError as error:  # 4xx and 5xx still count as answers
        return error.code
    except urllib.error.URLError, TimeoutError:  # no answer at all: count it, keep going
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--error-ratio", type=float, default=0.1, help="share of requests sent to /debug/fail")
    args = parser.parse_args()

    counts: dict[int, int] = {}
    end = time.time() + args.seconds
    while time.time() < end:
        pick = random.random()
        if pick < args.error_ratio:
            status = call(f"{args.url}/debug/fail")  # 500 when ENABLE_DEBUG_FAIL=true
        elif pick < 0.55:
            body = {"slo_percent": random.choice([99, 99.9, 99.95, 99.99]), "period_days": random.choice([7, 30, 365])}
            status = call(f"{args.url}/error-budget", "POST", body)
        elif pick < 0.9:
            status = call(f"{args.url}/risks/assess", "POST", {"slo_percent": 99.9, "risks": [RISK]})
        elif pick < 0.95:
            status = call(f"{args.url}/error-budget", "POST", {"slo_percent": 150, "period_days": 30})  # 422
        else:
            status = call(f"{args.url}/no-such-page")  # 404
        counts[status] = counts.get(status, 0) + 1
        time.sleep(0.05)
    print("requests sent by status code (0 = no answer):", dict(sorted(counts.items())))


if __name__ == "__main__":
    main()
