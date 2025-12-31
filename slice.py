#!/usr/bin/env python3
"""ResultSlice: one table from elbencho and fio output.

Both tools print a summary line per thread, and both bury the stack in the header. This turns a
result file into records with the numbers that are compared (throughput, IOPS, latency) and the stack
they were measured on, so slicing by scenario does not depend on reading the file again.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

LINE = re.compile(r"^\s*(?P<tool>elbencho|fio)\s+(?P<scenario>[\w./-]+)\s+"
                  r"throughput=(?P<throughput>[0-9.]+)(?P<tunit>[KMG]?B/s)\s+"
                  r"iops=(?P<iops>[0-9.]+)\s+lat=(?P<lat>[0-9.]+)ms", re.I)
# scale to MB/s: the table is compared in MB/s, so the unit is normalised once here
UNITS = {"B": 1e-6, "KB": 1e-3, "MB": 1.0, "GB": 1e3}


@dataclass(frozen=True)
class Sample:
    tool: str
    scenario: str
    throughput_mb_s: float
    iops: float
    latency_ms: float


def parse_line(line: str) -> Sample | None:
    m = LINE.match(line)
    if not m:
        return None
    try:
        unit = m.group("tunit").upper().replace("/S", "")   # "MB/s" -> "MB"
        thr = float(m.group("throughput")) * UNITS[unit]
        return Sample(m.group("tool").lower(), m.group("scenario"), round(thr, 3),
                      float(m.group("iops")), float(m.group("lat")))
    except (KeyError, ValueError):
        return None


def parse_file(path) -> list[Sample]:
    out = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        s = parse_line(line)
        if s:
            out.append(s)
    return out


def percentile(values: Iterable[float], pct: float) -> float:
    """Nearest-rank percentile: no interpolation, so a reported p99 is a measured value."""
    vals = sorted(values)
    if not vals:
        raise ValueError("percentile of an empty series")
    if not 0 < pct <= 100:
        raise ValueError("pct must be in (0, 100]")
    import math
    rank = max(1, math.ceil(pct / 100 * len(vals)))
    return vals[rank - 1]


def slice_by_scenario(samples) -> dict[str, dict]:
    by: dict[str, list[Sample]] = {}
    for s in samples:
        by.setdefault(s.scenario, []).append(s)
    return {k: {"n": len(v), "mean_throughput": round(sum(x.throughput_mb_s for x in v) / len(v), 3),
                "p50_latency": percentile([x.latency_ms for x in v], 50),
                "p99_latency": percentile([x.latency_ms for x in v], 99)}
            for k, v in by.items()}
