"""Periodically import advisor review replies."""

import argparse
import io
import time
from contextlib import redirect_stdout
from datetime import datetime
from backend.review_notifications import send_pending_notifications
from ingestion.import_review_replies import import_once


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=int, default=15)
    args = parser.parse_args()

    if args.interval < 10:
        parser.error("--interval must be at least 10 seconds.")

    print(
        f"Watching advisor replies: {args.interval}s between checks.",
        flush=True,
    )
    print("Keep this terminal running. Ctrl+C to stop.", flush=True)

    last_output = None
    failures = 0

    try:
        while True:
            try:
                buffer = io.StringIO()

                with redirect_stdout(buffer):
                    import_once()
                    send_pending_notifications()

                output = buffer.getvalue().strip()

                if output and output != last_output:
                    stamp = datetime.now().strftime("%H:%M:%S")
                    print(f"[{stamp}]\n{output}", flush=True)

                last_output = output
                failures = 0
                delay = args.interval

            except Exception as exc:
                failures += 1
                delay = min(
                    args.interval * (2 ** min(failures, 2)),
                    60,
                )
                print(
                    f"Reply check failed: {type(exc).__name__}: {exc}",
                    flush=True,
                )
                print(f"Retrying in {delay}s.", flush=True)

            time.sleep(delay)

    except KeyboardInterrupt:
        print("\nAdvisor reply watcher stopped.", flush=True)


if __name__ == "__main__":
    main()