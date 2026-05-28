#!/usr/bin/env python3
import argparse
import os
import sys
import time

from waf_log_gen.generator import EventGenerator
from waf_log_gen.sender import SyslogSender, _to_kv


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="WAF dummy log generator — sends traffic and web firewall logs via UDP syslog (RFC 5424)"
    )
    parser.add_argument("--host", default=os.environ.get("SYSLOG_HOST"),
                                                                    help="Syslog server hostname or IP (env: SYSLOG_HOST)")
    parser.add_argument("--port", type=int, default=int(os.environ.get("SYSLOG_PORT", 514)),
                                                                    help="Syslog UDP port (env: SYSLOG_PORT, default: 514)")
    parser.add_argument("--mode",           choices=["stream", "batch"],
                        default=os.environ.get("MODE", "stream"),
                        help="Generation mode (env: MODE, default: stream)")
    parser.add_argument("--count",          type=int,
                        default=int(os.environ.get("COUNT", 100)),
                        help="Number of events for batch mode (env: COUNT, default: 100)")
    parser.add_argument("--rate",           type=float,
                        default=float(os.environ.get("RATE", 10)),
                        help="Events per second for stream mode (env: RATE, default: 10)")
    parser.add_argument("--violation-rate", type=float,
                        default=float(os.environ.get("VIOLATION_RATE", 0.3)),
                        help="Fraction of events with DENY actions, 0.0–1.0 (env: VIOLATION_RATE, default: 0.3)")
    parser.add_argument("--suppress-rate",  type=float,
                        default=float(os.environ.get("SUPPRESS_RATE", 0.15)),
                        help="Fraction of events with SUPPRESS actions, 0.0–1.0 (env: SUPPRESS_RATE, default: 0.15)")
    parser.add_argument("--dry-run",        action="store_true",
                        help="Print logs to stdout instead of sending via syslog")
    return parser.parse_args()


def emit(log: dict, sender: SyslogSender | None, dry_run: bool) -> None:
    if dry_run:
        print(_to_kv(log))
    else:
        sender.send(log)


def run_batch(gen: EventGenerator, sender: SyslogSender | None, count: int, dry_run: bool) -> None:
    total_logs = 0
    for _ in range(count):
        for log in gen.generate_event():
            emit(log, sender, dry_run)
            total_logs += 1
    print(f"Sent {total_logs} log messages for {count} events.", file=sys.stderr)


def run_stream(gen: EventGenerator, sender: SyslogSender | None, rate: float, dry_run: bool) -> None:
    interval = 1.0 / rate
    total_logs = 0
    print(f"Streaming at {rate} events/sec. Press Ctrl+C to stop.", file=sys.stderr)
    try:
        while True:
            start = time.monotonic()
            for log in gen.generate_event():
                emit(log, sender, dry_run)
                total_logs += 1
            elapsed = time.monotonic() - start
            sleep_for = interval - elapsed
            if sleep_for > 0:
                time.sleep(sleep_for)
    except KeyboardInterrupt:
        print(f"\nStopped. Sent {total_logs} log messages.", file=sys.stderr)


def main() -> None:
    args = parse_args()

    if not args.dry_run and not args.host:
        print("error: syslog host is required — set --host or SYSLOG_HOST", file=sys.stderr)
        sys.exit(1)

    gen = EventGenerator(violation_rate=args.violation_rate, suppress_rate=args.suppress_rate)

    if args.dry_run:
        if args.mode == "batch":
            run_batch(gen, None, args.count, dry_run=True)
        else:
            run_stream(gen, None, args.rate, dry_run=True)
        return

    with SyslogSender(args.host, args.port) as sender:
        if args.mode == "batch":
            run_batch(gen, sender, args.count, dry_run=False)
        else:
            run_stream(gen, sender, args.rate, dry_run=False)


if __name__ == "__main__":
    main()
