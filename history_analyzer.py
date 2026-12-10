#!/usr/bin/env python3
"""
Browser History Analyzer
-------------------------
Reads YOUR OWN Chromium-based browser history (Chrome, Brave, Edge) and
prints a summary: most-visited sites, busiest hours/days, and totals.

This tool only ever touches the profile you explicitly point it at (your
own, by default) and only ever prints results to your own terminal or an
output file you choose. It does not run in the background, does not hide
what it's doing, and does not send data anywhere.

Usage:
    python3 history_analyzer.py                 # auto-detect your default profile
    python3 history_analyzer.py --path /custom/History
    python3 history_analyzer.py --top 20 --json report.json

Requirements:
    Python 3.8+, standard library only.
"""

import argparse
import json
import os
import platform
import shutil
import sqlite3
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone

# Chrome/Brave/Edge store timestamps as microseconds since 1601-01-01 UTC (the
# "WebKit epoch"). This offset converts that to a normal Unix timestamp.
WEBKIT_EPOCH_OFFSET_SECONDS = 11_644_473_600


def webkit_to_datetime(webkit_timestamp: int) -> datetime:
    """Convert a Chromium WebKit timestamp (microseconds since 1601-01-01) to a UTC datetime."""
    unix_seconds = webkit_timestamp / 1_000_000 - WEBKIT_EPOCH_OFFSET_SECONDS
    return datetime.fromtimestamp(unix_seconds, tz=timezone.utc)


def find_default_history_path() -> str | None:
    """
    Look for a History file in the most common Chrome/Brave/Edge profile
    locations for the current OS. Returns the first one found, or None.
    This never looks outside the current user's own home directory.
    """
    home = os.path.expanduser("~")
    system = platform.system()

    candidates = []
    if system == "Windows":
        local = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
        candidates = [
            os.path.join(local, "Google", "Chrome", "User Data", "Default", "History"),
            os.path.join(local, "BraveSoftware", "Brave-Browser", "User Data", "Default", "History"),
            os.path.join(local, "Microsoft", "Edge", "User Data", "Default", "History"),
        ]
    elif system == "Darwin":
        candidates = [
            os.path.join(home, "Library", "Application Support", "Google", "Chrome", "Default", "History"),
            os.path.join(home, "Library", "Application Support", "BraveSoftware", "Brave-Browser", "Default", "History"),
        ]
    else:  # Linux and friends
        candidates = [
            os.path.join(home, ".config", "google-chrome", "Default", "History"),
            os.path.join(home, ".config", "BraveSoftware", "Brave-Browser", "Default", "History"),
            os.path.join(home, ".config", "microsoft-edge", "Default", "History"),
        ]

    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def load_history(history_path: str) -> list[tuple[str, str, int, int]]:
    """
    Read (url, title, visit_count, last_visit_time) rows from a Chromium
    History SQLite file. The file is copied to a temp location first because
    the browser locks it while running.
    """
    if not os.path.exists(history_path):
        raise FileNotFoundError(f"No history file found at: {history_path}")

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_copy = os.path.join(tmp_dir, "History_copy")
        shutil.copy2(history_path, tmp_copy)

        con = sqlite3.connect(tmp_copy)
        try:
            cursor = con.cursor()
            cursor.execute(
                "SELECT url, title, visit_count, last_visit_time FROM urls "
                "ORDER BY last_visit_time DESC"
            )
            rows = cursor.fetchall()
        finally:
            con.close()
    return rows


def summarize(rows: list[tuple[str, str, int, int]], top_n: int = 10) -> dict:
    """Build a summary dict: top sites by visit count, visits by weekday/hour, totals."""
    total_visits = sum(r[2] for r in rows)
    total_urls = len(rows)

    top_sites = sorted(rows, key=lambda r: r[2], reverse=True)[:top_n]

    weekday_counts = Counter()
    hour_counts = Counter()
    for _, _, visit_count, last_visit_time in rows:
        if last_visit_time <= 0:
            continue
        dt = webkit_to_datetime(last_visit_time)
        weekday_counts[dt.strftime("%A")] += visit_count
        hour_counts[dt.hour] += visit_count

    return {
        "total_distinct_urls": total_urls,
        "total_visits": total_visits,
        "top_sites": [
            {"title": title or "(untitled)", "url": url, "visits": visits}
            for url, title, visits, _ in top_sites
        ],
        "visits_by_weekday": dict(weekday_counts),
        "busiest_hour_utc": hour_counts.most_common(1)[0][0] if hour_counts else None,
    }


def print_report(summary: dict) -> None:
    print("=" * 60)
    print("BROWSER HISTORY SUMMARY (your own profile only)")
    print("=" * 60)
    print(f"Distinct URLs visited: {summary['total_distinct_urls']:,}")
    print(f"Total visits recorded: {summary['total_visits']:,}")

    print("\nTop sites by visit count:")
    for i, site in enumerate(summary["top_sites"], start=1):
        print(f"  {i:>2}. {site['visits']:>5} visits  {site['title'][:50]}")
        print(f"       {site['url']}")

    if summary["visits_by_weekday"]:
        print("\nVisits by day of week:")
        for day, count in sorted(
            summary["visits_by_weekday"].items(),
            key=lambda kv: kv[1],
            reverse=True,
        ):
            print(f"  {day:<10} {count:,}")

    if summary["busiest_hour_utc"] is not None:
        print(f"\nBusiest hour (UTC): {summary['busiest_hour_utc']:02d}:00")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(
        description="Summarize your own Chromium-based browser history (Chrome/Brave/Edge)."
    )
    parser.add_argument(
        "--path",
        help="Path to a 'History' SQLite file. Defaults to auto-detecting your profile.",
    )
    parser.add_argument(
        "--top", type=int, default=10, help="How many top sites to show (default: 10)."
    )
    parser.add_argument(
        "--json", metavar="FILE", help="Also write the summary as JSON to this file."
    )
    args = parser.parse_args()

    history_path = args.path or find_default_history_path()
    if not history_path:
        print(
            "Could not auto-detect a browser History file. "
            "Pass one explicitly with --path /path/to/History",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"Reading history from: {history_path}\n")

    try:
        rows = load_history(history_path)
    except (FileNotFoundError, sqlite3.OperationalError) as e:
        print(f"Error: {e}", file=sys.stderr)
        print(
            "Tip: close your browser first if the file is locked, or "
            "pass --path to point at a copy.",
            file=sys.stderr,
        )
        sys.exit(1)

    if not rows:
        print("No history rows found.")
        return

    summary = summarize(rows, top_n=args.top)
    print_report(summary)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        print(f"\nJSON report written to: {args.json}")


if __name__ == "__main__":
    main()
