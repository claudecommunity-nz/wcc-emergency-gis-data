#!/usr/bin/env python3
"""09 — A live situation board in your terminal.

    python3 examples/09_live_dashboard.py            # runs until you press Ctrl-C
    python3 examples/09_live_dashboard.py --frames 5 # five frames then exit
    python3 examples/09_live_dashboard.py --fast     # short poll intervals, for a demo

A note on "live", because it matters for what you build this weekend:

    None of this data changes once a second. River gauges report every five
    minutes, NZTA road events shift over minutes to hours, MetService alerts
    over hours. Polling any of them at 1 Hz would show you the same numbers
    over and over while hammering a council server.

So the screen redraws every second — clocks tick, ages count up, latency moves —
but each upstream is fetched only as often as it actually changes. That split
between *render rate* and *poll rate* is the whole trick, and it is what you
want in a dashboard module too.

Sources are fetched on background threads, so one slow service never freezes
the display; a stalled feed just goes grey and keeps showing its last good
value with an age beside it.
"""
import argparse
import shutil
import sys
import threading
import time
from collections import deque
from datetime import datetime

import _bootstrap  # noqa: F401
import wcc_gis

# ── terminal ──────────────────────────────────────────────────────────────
CSI = "\x1b["
DIM, BOLD, RESET = f"{CSI}2m", f"{CSI}1m", f"{CSI}0m"
RED, GREEN, AMBER, BLUE, GREY = (f"{CSI}31m", f"{CSI}32m", f"{CSI}33m",
                                 f"{CSI}36m", f"{CSI}90m")
SPARK = "▁▂▃▄▅▆▇█"
START_TIME = time.time()


def sparkline(values, width=24):
    """A tiny inline chart. Flat input renders flat, not noise."""
    values = list(values)[-width:]
    if not values:
        return DIM + "·" * width + RESET
    low, high = min(values), max(values)
    if high - low < 1e-9:
        return DIM + "─" * len(values) + RESET
    scale = (len(SPARK) - 1) / (high - low)
    return "".join(SPARK[int((v - low) * scale)] for v in values)


def ago(when):
    if when is None:
        return "never"
    seconds = int(time.time() - when)
    if seconds < 60:
        return f"{seconds}s ago"
    if seconds < 3600:
        return f"{seconds // 60}m ago"
    return f"{seconds // 3600}h ago"


# ── a polled source ───────────────────────────────────────────────────────

class Feed:
    """One upstream, polled on its own schedule in the background.

    `every` is how often the real data changes — not how often we redraw.
    """

    def __init__(self, name, every, fetch):
        self.name, self.every, self.fetch = name, every, fetch
        self.value = None
        self.error = None
        self.updated = None
        self.latency = deque(maxlen=30)
        self.polls = 0
        self._next = 0.0
        self._busy = False
        self._lock = threading.Lock()

    def tick(self):
        """Start a poll if this feed is due and not already mid-flight."""
        if self._busy or time.time() < self._next:
            return
        self._busy = True
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        started = time.time()
        try:
            value = self.fetch()
            with self._lock:
                self.value, self.error, self.updated = value, None, time.time()
        except Exception as exc:                      # noqa: BLE001 — shown on screen
            with self._lock:
                self.error = f"{type(exc).__name__}: {exc}"[:60]
        finally:
            with self._lock:
                self.latency.append((time.time() - started) * 1000)
                self.polls += 1
            self._next = time.time() + self.every
            self._busy = False

    @property
    def status(self):
        if self._busy and self.updated is None:
            return AMBER, "fetching"
        if self.error:
            return RED, "error"
        if self.updated is None:
            return GREY, "waiting"
        return GREEN, "ok"


# ── what we actually watch ────────────────────────────────────────────────

GAUGES = [
    ("Hutt R · Taita Gorge", "Hutt River at Taita Gorge", "Flow"),
    ("Hutt R · Kaitoke", "Hutt River at Kaitoke", "Flow"),
    ("Akatarawa R · Cemetery", "Akatarawa River at Cemetery", "Flow"),
    ("Porirua Str · Town Centre", "Porirua Stream at Town Centre", "Stage"),
]


def read_gauges():
    out = []
    for label, site, measurement in GAUGES:
        try:
            readings = wcc_gis.hilltop_data(site, measurement, "PT6H")
            if not readings:
                raise ValueError("no readings")
            out.append({
                "label": label, "measurement": measurement,
                "series": [r["value"] for r in readings],
                "latest": readings[-1]["value"],
                "at": readings[-1]["time"],
                # Units come off the reading. Hardcoding them is how flow ends
                # up labelled l/s when the server says m³/sec.
                "units": readings[-1].get("units") or "",
            })
        except Exception:                             # noqa: BLE001
            out.append({"label": label, "measurement": measurement,
                        "series": [], "latest": None, "at": None, "units": ""})
    return out


# The Wellington region, a bit wider than the city, for filtering national feeds.
REGION = (174.2, -41.7, 176.4, -40.6)


def read_road_events():
    """Unresolved NZTA events, region first then the national tally."""
    fields = ["eventId", "eventType", "eventDescription", "locationArea",
              "impact", "status", "eventModified"]
    local = wcc_gis.features("nzta-warnings", layer=0, out_fields=fields, bbox=REGION)
    national = wcc_gis.count("nzta-warnings", layer=0)
    open_local = [e for e in local if (e.get("status") or "").lower() != "resolved"]
    return {"local": open_local, "local_all": len(local), "national": national}


def read_weather_alerts():
    """CAP alerts, closest to Wellington first — the feed is nationwide."""
    fields = ["identifier", "info_headline", "info_area_areaDesc", "info_severity",
              "info_event", "sent"]
    alerts = wcc_gis.features("metservice-warnings", out_fields=fields)
    centre_lat, centre_lng = -41.29, 174.78
    alerts.sort(key=lambda a: ((a.get("lat") or 0) - centre_lat) ** 2
                            + ((a.get("lng") or 0) - centre_lng) ** 2)
    return alerts


# ── rendering ─────────────────────────────────────────────────────────────

def rule(width, label=""):
    if not label:
        return DIM + "─" * width + RESET
    return DIM + f"── {label} " + "─" * max(0, width - len(label) - 4) + RESET


FIRST_SEEN = {}          # event id -> when we first saw it
NEW_FOR_SECONDS = 45     # long enough to notice on a wall display


def note_new_events(roads_value):
    """Remember when each event first appeared, so NEW can persist.

    Flagging only on the poll that discovered it would show NEW for a single
    frame — one second — which nobody would catch.
    """
    if not roads_value:
        return
    now = time.time()
    for event in roads_value.get("local", []):
        FIRST_SEEN.setdefault(event.get("eventId"), now)


def is_new(event_id):
    first = FIRST_SEEN.get(event_id)
    # Everything is "new" on the very first poll; that is not interesting.
    return bool(first) and len(FIRST_SEEN) > 0 and 0 < time.time() - first < NEW_FOR_SECONDS \
        and first > START_TIME + 5


def render(feeds, frame, started, interval, width):
    gauges, roads, alerts = feeds["gauges"], feeds["roads"], feeds["alerts"]
    note_new_events(roads.value)
    out = []

    now = datetime.now().strftime("%H:%M:%S")
    uptime = int(time.time() - started)
    title = f"{BOLD}WELLINGTON — LIVE SITUATION BOARD{RESET}"
    out.append(f"{title}  {DIM}{now} NZST · up {uptime // 60:02d}:{uptime % 60:02d} "
               f"· frame {frame}{RESET}")
    out.append(rule(width))

    # ── river gauges ──
    out.append(rule(width, "RIVER GAUGES"))
    for g in (gauges.value or []):
        if g["latest"] is None:
            out.append(f"  {g['label']:<26} {GREY}no current reading{RESET}")
            continue
        series = g["series"]
        trend = ""
        if len(series) > 12:
            change = series[-1] - series[-12]
            trend = (f"{GREEN}▲{RESET}" if change > 0.01 else
                     f"{BLUE}▼{RESET}" if change < -0.01 else f"{GREY}={RESET}")
        unit = g["units"]
        out.append(f"  {g['label']:<26} {BOLD}{g['latest']:>9,.2f}{RESET} {unit:<7} "
                   f"{trend} {sparkline(series)} {DIM}{len(series)} pts/6h{RESET}")
    if gauges.error:
        out.append(f"  {RED}{gauges.error}{RESET}")
    out.append(f"  {DIM}polled every {gauges.every}s · gauges report every 5 min · "
               f"updated {ago(gauges.updated)}{RESET}")
    out.append("")

    # ── road events ──
    data = roads.value or {}
    local = data.get("local", [])
    out.append(rule(width, f"NZTA ROAD EVENTS  ({len(local)} open in the Wellington "
                           f"region · {data.get('national', '—')} nationwide)"))
    by_impact = {}
    for e in local:
        key = e.get("impact") or "?"
        by_impact[key] = by_impact.get(key, 0) + 1
    if by_impact:
        out.append("  " + "  ".join(f"{k} {BOLD}{v}{RESET}" for k, v in
                                    sorted(by_impact.items(), key=lambda kv: -kv[1])))
    for e in local[:4]:
        mark = f"{GREEN}NEW{RESET}" if is_new(e.get("eventId")) else f"{AMBER}▪{RESET} "
        where = (e.get("locationArea") or "?")[:38]
        what = (e.get("eventDescription") or e.get("eventType") or "")[:22]
        out.append(f"  {mark} {where:<38} {DIM}{what}{RESET}")
    if not local:
        out.append(f"  {GREY}nothing open in the region{RESET}")
    out.append(f"  {DIM}polled every {roads.every}s · updated {ago(roads.updated)}{RESET}")
    out.append("")

    # ── weather ──
    active = alerts.value or []
    out.append(rule(width, f"METSERVICE ALERTS  ({len(active)} active nationwide, "
                           f"nearest first)"))
    for a in active[:4]:
        severity = a.get("info_severity") or ""
        colour = RED if severity in ("Severe", "Extreme") else AMBER
        headline = (a.get("info_headline") or a.get("info_event") or "alert")[:34]
        area = (a.get("info_area_areaDesc") or "")[:30]
        out.append(f"  {colour}▪{RESET} {headline:<34} {DIM}{area:<30} {severity}{RESET}")
    if not active:
        out.append(f"  {GREY}nothing active{RESET}")
    out.append(f"  {DIM}polled every {alerts.every}s · updated {ago(alerts.updated)}{RESET}")
    out.append("")

    # ── feed health: the one thing that really does change every poll ──
    out.append(rule(width, "FEED HEALTH"))
    for feed in feeds.values():
        colour, label = feed.status
        last = f"{feed.latency[-1]:6.0f} ms" if feed.latency else "     — "
        out.append(f"  {colour}●{RESET} {feed.name:<22} {label:<9} {last}  "
                   f"{sparkline(feed.latency, 20)} {DIM}{feed.polls} polls{RESET}")

    out.append("")
    out.append(f"{DIM}redrawing every {interval}s · each source polled at its own rate "
               f"· Ctrl-C to quit{RESET}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interval", type=float, default=1.0,
                    help="seconds between redraws (default 1)")
    ap.add_argument("--frames", type=int, default=0,
                    help="stop after N frames (0 = run until Ctrl-C)")
    ap.add_argument("--fast", action="store_true",
                    help="short poll intervals for a demo — do not leave this running")
    args = ap.parse_args()

    # Poll intervals matched to how fast each source really moves. --fast
    # shortens them for a demo; it is not how you would leave this running.
    every = (20, 15, 30) if args.fast else (60, 45, 180)
    feeds = {
        "gauges": Feed("Hilltop gauges", every[0], read_gauges),
        "roads": Feed("NZTA road events", every[1], read_road_events),
        "alerts": Feed("MetService alerts", every[2], read_weather_alerts),
    }

    interactive = sys.stdout.isatty()
    if interactive:
        sys.stdout.write(f"{CSI}?1049h{CSI}?25l")     # alt screen, hide cursor
    started, frame = time.time(), 0
    try:
        while True:
            frame += 1
            for feed in feeds.values():
                feed.tick()
            width = shutil.get_terminal_size((100, 40)).columns
            lines = render(feeds, frame, started, args.interval, min(width, 110))
            if interactive:
                sys.stdout.write(f"{CSI}H{CSI}J" + "\n".join(lines) + "\n")
            else:
                print("\n".join(lines) + "\n")
            sys.stdout.flush()
            if args.frames and frame >= args.frames:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        pass
    finally:
        if interactive:
            sys.stdout.write(f"{CSI}?25h{CSI}?1049l")  # restore
            sys.stdout.flush()
        print("stopped.")


if __name__ == "__main__":
    main()
