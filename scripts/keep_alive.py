"""Render bepul servisini uyg'oq ushlab turadigan ping skripti.

Render bepul web servisi ~15 daqiqa harakatsizlikdan keyin uxlaydi. Uni
faqat tashqaridan kelgan so'rov uyg'otadi, shuning uchun bu skript
`/health` ga muntazam (standart: har 10 daqiqada) murojaat qiladi.

Ishlatish (lokal kompyuterda, terminal ochiq turganda):

    python -m scripts.keep_alive

Sinov uchun qisqa interval va cheklangan urinishlar:

    python -m scripts.keep_alive --interval 15 --count 3

Boshqa manzil uchun:

    python -m scripts.keep_alive --url https://mening-saytim.onrender.com

Skriptni to'xtatish: Ctrl+C.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime

import httpx

DEFAULT_URL = "https://taskflow-xurshid.onrender.com"
DEFAULT_INTERVAL = 600  # 10 daqiqa
RETRY_DELAY = 15  # urinishlar orasidagi kutish (soniya)


def _timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ping(client: httpx.Client, url: str, timeout: float, retries: int) -> bool:
    """Bitta `/health` so'rovini yuboradi, xatoda `retries` marta qayta urinadi."""
    for attempt in range(1, retries + 1):
        started = time.perf_counter()
        try:
            response = client.get(url, timeout=timeout)
            elapsed = time.perf_counter() - started
            if response.status_code == 200:
                print(f"[{_timestamp()}] OK  {url} 200 ({elapsed:.1f}s)")
                return True
            print(
                f"[{_timestamp()}] HTTP {response.status_code} "
                f"({attempt}/{retries}, {elapsed:.1f}s)"
            )
        except httpx.HTTPError as exc:
            elapsed = time.perf_counter() - started
            print(
                f"[{_timestamp()}] Xato: {exc.__class__.__name__} "
                f"({attempt}/{retries}, {elapsed:.1f}s)"
            )

        if attempt < retries:
            time.sleep(RETRY_DELAY)

    return False


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render servisini /health orqali uyg'oq ushlab turadi.",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help=f"Servis manzili (standart: {DEFAULT_URL})",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_INTERVAL,
        help=f"So'rovlar orasidagi soniya (standart: {DEFAULT_INTERVAL})",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=90,
        help="Bitta so'rov uchun kutish, soniya (standart: 90 — uyg'onishga yetadi)",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=3,
        help="Bitta pingdagi urinishlar soni (standart: 3)",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=0,
        help="Nechta pingdan keyin to'xtash; 0 — cheksiz (standart: 0)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    health_url = f"{args.url.rstrip('/')}/health"

    print(f"Keep-alive boshlandi: {health_url}")
    print(f"Interval: {args.interval}s, timeout: {args.timeout}s, urinishlar: {args.retries}")
    print("To'xtatish: Ctrl+C\n")

    done = 0
    failures = 0
    try:
        with httpx.Client(follow_redirects=True) as client:
            while True:
                if ping(client, health_url, args.timeout, args.retries):
                    failures = 0
                else:
                    failures += 1
                done += 1

                if args.count and done >= args.count:
                    break

                print(f"Keyingi so'rov {args.interval} soniyadan keyin...\n")
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nTo'xtatildi.")
        return 0

    print(f"\nTugadi: {done} ping, {failures} muvaffaqiyatsiz.")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
