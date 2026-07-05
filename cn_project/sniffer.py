import argparse
import signal
import sys
import threading
import time
from collections import Counter, deque
from dataclasses import dataclass
from typing import Deque, Optional, Tuple

from rich import box
from rich.console import Console
from rich.live import Live
from rich.table import Table
from scapy.all import TCP, sniff

console = Console()


@dataclass
class HttpEvent:
    timestamp: float
    src: str
    dst: str
    host: str
    method: Optional[str]
    url: Optional[str]
    status_code: Optional[int]
    length: int


class TrafficStats:
    def __init__(self) -> None:
        self.total_packets = 0
        self.total_bytes = 0
        self.methods = Counter()
        self.status_codes = Counter()

    def update(self, event: HttpEvent) -> None:
        self.total_packets += 1
        self.total_bytes += event.length
        if event.method:
            self.methods[event.method] += 1
        if event.status_code:
            self.status_codes[event.status_code] += 1


def parse_http_payload(raw: bytes) -> Tuple[Optional[str], Optional[str], Optional[int], Optional[str]]:
    """
    Returns (method, url, status_code, host)
    """
    try:
        text = raw.decode("utf-8", errors="ignore")
    except Exception:
        return None, None, None, None

    lines = text.split("\r\n")
    if not lines:
        return None, None, None, None

    first = lines[0]
    method = url = host = None
    status_code = None

    if first.startswith(("GET ", "POST ")):
        parts = first.split()
        if len(parts) >= 2:
            method, url = parts[0], parts[1]
    elif first.startswith("HTTP/1.") or first.startswith("HTTP/2"):
        parts = first.split()
        if len(parts) >= 2 and parts[1].isdigit():
            status_code = int(parts[1])

    for line in lines[1:10]:
        if line.lower().startswith("host:"):
            host = line.split(":", 1)[1].strip()
            break

    return method, url, status_code, host


def build_tables(events: Deque[HttpEvent], stats: TrafficStats) -> Table:
    table = Table(title="HTTP Traffic", box=box.MINIMAL_DOUBLE_HEAD, expand=True)
    table.add_column("Time", width=8)
    table.add_column("Src -> Dst", width=28)
    table.add_column("Method", width=8)
    table.add_column("URL", overflow="fold")
    table.add_column("Host", width=24, overflow="fold")
    table.add_column("Status", width=8)
    table.add_column("Len", width=6, justify="right")

    for ev in list(events)[-25:]:
        ts = time.strftime("%H:%M:%S", time.localtime(ev.timestamp))
        direction = f"{ev.src} -> {ev.dst}"
        table.add_row(
            ts,
            direction,
            ev.method or "",
            ev.url or "",
            ev.host or "",
            str(ev.status_code) if ev.status_code else "",
            str(ev.length),
        )

    stats_table = Table(title="Stats", box=box.MINIMAL, expand=True)
    stats_table.add_column("Metric")
    stats_table.add_column("Value", justify="right")
    stats_table.add_row("Packets", str(stats.total_packets))
    stats_table.add_row("Bytes", str(stats.total_bytes))
    if stats.methods:
        stats_table.add_row("Methods", ", ".join(f"{m}:{c}" for m, c in stats.methods.items()))
    if stats.status_codes:
        stats_table.add_row("Status", ", ".join(f"{s}:{c}" for s, c in stats.status_codes.items()))

    outer = Table.grid(expand=True)
    outer.add_row(table)
    outer.add_row(stats_table)
    return outer


def sniff_packets(
    iface: Optional[str],
    bpf: str,
    events: Deque[HttpEvent],
    stats: TrafficStats,
    max_events: int,
    stop_event: threading.Event,
) -> None:
    def handle(pkt):
        if stop_event.is_set():
            return True
        if not pkt.haslayer(TCP):
            return
        tcp_layer = pkt[TCP]
        payload = bytes(tcp_layer.payload)
        if not payload:
            return

        method, url, status_code, host = parse_http_payload(payload)
        if not any([method, status_code]):
            return

        event = HttpEvent(
            timestamp=time.time(),
            src=f"{pkt[0][1].src}:{tcp_layer.sport}",
            dst=f"{pkt[0][1].dst}:{tcp_layer.dport}",
            host=host or "",
            method=method,
            url=url,
            status_code=status_code,
            length=len(payload),
        )
        events.append(event)
        if len(events) > max_events:
            events.popleft()
        stats.update(event)

    sniff(
        iface=iface,
        filter=bpf,
        prn=handle,
        store=False,
        stop_filter=lambda _: stop_event.is_set(),
    )


def run_dashboard(iface: Optional[str], bpf: str, max_events: int, show_dashboard: bool) -> None:
    events: Deque[HttpEvent] = deque()
    stats = TrafficStats()
    stop_event = threading.Event()

    def shutdown(signum=None, frame=None):
        stop_event.set()
        console.print("\nStopping capture...")

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    worker = threading.Thread(
        target=sniff_packets,
        args=(iface, bpf, events, stats, max_events, stop_event),
        daemon=True,
    )
    worker.start()

    if show_dashboard:
        with Live(refresh_per_second=4, console=console) as live:
            while worker.is_alive() and not stop_event.is_set():
                live.update(build_tables(events, stats))
                time.sleep(0.25)
    else:
        while worker.is_alive() and not stop_event.is_set():
            if events:
                ev = events[-1]
                console.print(
                    f"[{time.strftime('%H:%M:%S')}] {ev.src} -> {ev.dst} "
                    f"{ev.method or ''} {ev.url or ''} {ev.status_code or ''} "
                    f"host={ev.host} len={ev.length}"
                )
            time.sleep(0.5)

    stop_event.set()
    worker.join(timeout=2)
    console.print("Capture stopped.")
    console.print(build_tables(events, stats))


def list_interfaces() -> None:
    from scapy.all import get_if_list

    console.print("Available interfaces:")
    for name in get_if_list():
        console.print(f"- {name}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="HTTP packet sniffer with dashboard")
    parser.add_argument("--iface", help="Interface name (use --list to show options)")
    parser.add_argument("--list", action="store_true", help="List interfaces and exit")
    parser.add_argument("--bpf", default="tcp port 80 or port 8080 or port 8000", help="BPF filter")
    parser.add_argument("--max-events", type=int, default=50, help="Max recent events to keep/display")
    parser.add_argument("--no-dashboard", action="store_true", help="Disable live dashboard output")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.list:
        list_interfaces()
        return

    console.print(f"Starting capture on iface={args.iface or 'default'} filter='{args.bpf}'")
    run_dashboard(
        iface=args.iface,
        bpf=args.bpf,
        max_events=args.max_events,
        show_dashboard=not args.no_dashboard,
    )


if __name__ == "__main__":
    try:
        main()
    except PermissionError:
        console.print("[red]Permission denied: try running as Administrator/root for packet capture.[/red]")
    except KeyboardInterrupt:
        console.print("\nInterrupted.")
        sys.exit(0)

