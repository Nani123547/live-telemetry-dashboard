"""Small, deterministic-when-seeded synthetic sensor generator."""

import math
import random

SENSORS = {
    "temperature": {"unit": "°C", "min": -40.0, "max": 125.0, "baseline": 24.0},
    "vibration": {"unit": "mm/s", "min": 0.0, "max": 50.0, "baseline": 3.5},
    "pressure": {"unit": "kPa", "min": 80.0, "max": 1200.0, "baseline": 310.0},
}
MAX_DEVICES = 1000


class Simulator:
    def __init__(self, device_count: int = 300, seed: int | None = None):
        self.rng = random.Random(seed)
        self.sequence = 0
        self.tick_number = 0
        self.configure(device_count)

    def configure(self, device_count: int) -> None:
        if isinstance(device_count, bool) or not isinstance(device_count, int):
            raise ValueError("Device count must be an integer.")
        if not 1 <= device_count <= MAX_DEVICES:
            raise ValueError(f"Choose 1–{MAX_DEVICES} devices.")
        self.device_count = device_count

    def device_ids(self) -> set[str]:
        return {f"device-{i:04d}" for i in range(self.device_count)}

    def batch(self, now: float, inject_faults: bool = True) -> list[dict]:
        """One reading/device/second; a fifth goes quiet for 12 ticks."""
        self.tick_number += 1
        rows = []
        for i in range(self.device_count):
            # A visible outage, not just random packet loss: online TTL is 5 seconds.
            if 20 <= self.tick_number % 45 < 32 and i % 5 == 0:
                continue
            sensor = tuple(SENSORS)[i % 3]
            spec = SENSORS[sensor]
            self.sequence += 1
            amplitude = {"temperature": 2.5, "vibration": 0.7, "pressure": 18}[sensor]
            value = spec["baseline"] + amplitude * (
                math.sin(self.tick_number / 6 + i / 20) + self.rng.gauss(0, 0.3)
            )
            row = {
                "event_id": f"event-{self.sequence}",
                "device_id": f"device-{i:04d}",
                "sensor": sensor,
                "timestamp": now,
                "value": round(value, 3),
            }
            fault = self.rng.random() if inject_faults else 1.0
            if fault < 0.025:
                row["value"] = None
            elif fault < 0.05:
                row["value"] = spec["max"] + 100
            elif fault < 0.075:
                row["timestamp"] = now - 30
            rows.append(row)
            if 0.075 <= fault < 0.10:
                rows.append(row.copy())
        return rows
