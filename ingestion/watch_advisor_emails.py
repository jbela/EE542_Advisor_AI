"""Automatically import registered advisor emails."""

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def stamp():
    return datetime.now().astimezone().strftime("%H:%M:%S")


def import_once():
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ingestion.import_advisor_emails",
        ],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )

    if result.returncode != 0:
        detail = (
            result.stderr.strip()
            or result.stdout.strip()
        )
        raise RuntimeError(
            detail or "Email import failed."
        )

    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--interval",
        type=int,
        default=15,
    )
    args = parser.parse_args()

    if args.interval < 10:
        parser.error(
            "--interval must be at least 10 seconds."
        )

    print(
        f"Watching advisor emails: "
        f"{args.interval}s between checks.",
        flush=True,
    )
    print(
        "Keep this terminal running. "
        "Press Ctrl+C to stop.",
        flush=True,
    )

    last_output = None
    failures = 0

    try:
        while True:
            try:
                output = import_once()

                if output and output != last_output:
                    print(output, flush=True)

                last_output = output
                failures = 0
                delay = args.interval

                print(
                    f"[{stamp()}] Inbox check complete.",
                    flush=True,
                )

            except Exception as error:
                failures += 1
                delay = min(
                    args.interval
                    * (2 ** min(failures, 5)),
                    300,
                )

                print(
                    f"[{stamp()}] Import failed: {error}",
                    flush=True,
                )
                print(
                    f"Retrying in {delay}s.",
                    flush=True,
                )

            time.sleep(delay)

    except KeyboardInterrupt:
        print(
            "\nAdvisor email watcher stopped.",
            flush=True,
        )


if __name__ == "__main__":
    main()