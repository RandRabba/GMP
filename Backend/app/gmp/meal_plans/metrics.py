"""Operational counters of the GMP service, in the Prometheus text format (GET /gmp/internal/metrics).

They hold counts and durations only. Labels are route templates, methods, status codes and the engine's own fixed
codes - never an id, a name, a token or a health value. Counters are in process memory: every server instance has its
own, and a restart starts from zero (monitor.py and Prometheus both handle that).
"""
from __future__ import annotations

import os
import threading
from collections import Counter

TOKEN_ENV = "DMS_GMP_METRICS_TOKEN"
MIN_TOKEN = 32
BUCKETS = (0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0)               # seconds
HELP = {
    "gmp_requests_total": "GMP requests by method, route template and status",
    "gmp_plan_requests_total": "Plan requests by outcome; a refusal with its first reason code",
    "gmp_target_calculations_refused_total": "Target calculations that gave no targets, by the fixed reason code",
    "gmp_glucose_events_total": "Recorded glucose events by the action taken",
    "gmp_regenerations_total": "Runs of an owed critical-glucose regeneration by result",
    "gmp_assessment_purges_total": "Runs of the assessment clean-up by result",
}


def token() -> str | None:
    """The configured scrape token; None when it is missing or too short (the endpoint then answers 503)."""
    value = os.environ.get(TOKEN_ENV, "")
    return value if len(value) >= MIN_TOKEN else None


class Metrics:
    def __init__(self):
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._counts: Counter = Counter()
            self._buckets: Counter = Counter()
            self._seconds: Counter = Counter()

    def count(self, name: str, **labels) -> None:
        if name not in HELP:
            raise ValueError(f"unknown metric {name}")
        with self._lock:
            self._counts[(name, tuple(sorted((k, str(v)) for k, v in labels.items())))] += 1

    def request(self, method: str, route: str, status: int, seconds: float) -> None:
        self.count("gmp_requests_total", method=method, route=route, status=status)
        with self._lock:
            for b in BUCKETS:
                self._buckets[(route, b)] += seconds <= b
            self._seconds[route] += seconds
            self._buckets[(route, "+Inf")] += 1

    def render(self) -> str:
        with self._lock:
            counts, buckets, seconds = dict(self._counts), dict(self._buckets), dict(self._seconds)
        out = []
        for name, text in HELP.items():
            out += [f"# HELP {name} {text}", f"# TYPE {name} counter"]
            out += [f"{name}{_labels(labels)} {n}" for (m, labels), n in sorted(counts.items()) if m == name]
        name = "gmp_request_seconds"
        out += [f"# HELP {name} Time to answer by route template", f"# TYPE {name} histogram"]
        for route in sorted(seconds):
            for b in (*BUCKETS, "+Inf"):
                out.append(f"{name}_bucket{_labels((('route', route), ('le', b)))} {buckets[(route, b)]}")
            out.append(f"{name}_sum{_labels((('route', route),))} {seconds[route]:.6f}")
            out.append(f"{name}_count{_labels((('route', route),))} {buckets[(route, '+Inf')]}")
        return "\n".join(out) + "\n"


def _labels(pairs) -> str:
    esc = lambda v: str(v).replace("\\", r"\\").replace('"', r'\"').replace("\n", r"\n")              # noqa: E731
    return "{" + ",".join(f'{k}="{esc(v)}"' for k, v in pairs) + "}" if pairs else ""


metrics = Metrics()
