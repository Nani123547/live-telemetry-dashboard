"""Vectorized quality gates with exclusive rejection reasons and bounded dedupe."""

from collections import deque
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.simulator import SENSORS

REASONS = ("missing", "out_of_range", "duplicated", "late")
REQUIRED = ("event_id", "device_id", "sensor", "timestamp", "value")


@dataclass
class ValidationResult:
    accepted: list[dict]
    rejected: dict[str, int]


class Validator:
    def __init__(self, max_age: float = 10.0, dedupe_capacity: int = 100_000):
        if max_age <= 0 or dedupe_capacity < 1:
            raise ValueError("Validation limits must be positive.")
        self.max_age = max_age
        self.capacity = dedupe_capacity
        self.seen: set[str] = set()
        self.order: deque[str] = deque()

    def validate(self, rows: list[dict], now: float) -> ValidationResult:
        counts = dict.fromkeys(REASONS, 0)
        if not rows:
            return ValidationResult([], counts)
        frame = pd.DataFrame(rows).reindex(columns=REQUIRED)
        values = pd.to_numeric(frame["value"], errors="coerce")
        times = pd.to_numeric(frame["timestamp"], errors="coerce")
        strings_ok = pd.Series(True, index=frame.index)
        for column in ("event_id", "device_id", "sensor"):
            strings_ok &= frame[column].map(lambda value: isinstance(value, str) and bool(value.strip()))
        missing = (
            frame.isna().any(axis=1)
            | values.isna()
            | times.isna()
            | ~strings_ok
            | ~frame["sensor"].isin(SENSORS)
        )
        lower = frame["sensor"].map({k: v["min"] for k, v in SENSORS.items()})
        upper = frame["sensor"].map({k: v["max"] for k, v in SENSORS.items()})
        out_of_range = ~np.isfinite(values) | (values < lower) | (values > upper)
        duplicate = frame["event_id"].duplicated() | frame["event_id"].isin(self.seen)
        late = ~np.isfinite(times) | (now - times > self.max_age) | (times > now + 2)
        remaining = pd.Series(True, index=frame.index)
        # Each row gets exactly one reason, in this documented priority order.
        for reason, mask in zip(REASONS, (missing, out_of_range, duplicate, late)):
            rejected = remaining & mask
            counts[reason] = int(rejected.sum())
            remaining &= ~mask
        accepted = frame.loc[remaining].copy()
        accepted["value"] = values.loc[remaining]
        accepted["timestamp"] = times.loc[remaining]
        # Remember every well-formed identifier, including rejected events.
        for event_id in frame.loc[strings_ok, "event_id"]:
            if event_id not in self.seen:
                if len(self.order) >= self.capacity:
                    self.seen.remove(self.order.popleft())
                self.order.append(event_id)
                self.seen.add(event_id)
        return ValidationResult(accepted.to_dict(orient="records"), counts)
