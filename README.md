Browser History Analyzer

A command-line tool that reads your own Chromium-based browser history (Chrome, Brave, or Edge) and summarizes it: most-visited sites, busiest days/hours, and total visit counts.

You run it yourself, on your own machine, against your own profile (or a profile path you explicitly pass in). It never runs in the background, never writes anywhere you didn't ask it to, and never sends data anywhere — everything stays local and prints to your terminal (or a JSON file you name).

What it demonstrates
SQLite: copying and querying a real Chromium History database (sqlite3, SELECT, handling a locked file by working on a copy).
Python standard library: argparse for a proper CLI, pathlib/os for cross-platform path handling, collections.Counter for aggregation.
Date/time handling: converting Chromium's WebKit timestamp format (microseconds since 1601-01-01) into normal, human-readable dates.
Cross-platform logic: auto-detecting the default browser profile location on Windows, macOS, and Linux.
Clean CLI design: sensible defaults, explicit overrides (--path, --top, --json), and clear error messages.
Requirements
Python 3.10+
No third-party dependencies — standard library only
Usage
bash
# Auto-detect your default Chrome/Brave/Edge profile
python3 history_analyzer.py

# Point it at a specific History file
python3 history_analyzer.py --path "/path/to/History"

# Show the top 20 sites and also save a JSON report
python3 history_analyzer.py --top 20 --json report.json

Example output:

============================================================
BROWSER HISTORY SUMMARY (your own profile only)
============================================================
Distinct URLs visited: 5
Total visits recorded: 137

Top sites by visit count:
   1.    42 visits  GitHub
       https://github.com
   2.    37 visits  Stack Overflow
       https://stackoverflow.com
   ...

Visits by day of week:
  Thursday   137

Busiest hour (UTC): 20:00
============================================================
Notes
If your browser is open, the History file may be locked. The script copies it to a temporary file before reading, so this normally isn't a problem — but if you do hit a lock error, close the browser and retry.
Timestamps are reported in UTC.
This tool is read-only: it never modifies your browser's history file.
Why I built this

I wanted a small, honest project that shows I can work with real-world data formats (SQLite, WebKit timestamps) and write a CLI tool that's actually pleasant to use — rather than a toy "hello world" script.
