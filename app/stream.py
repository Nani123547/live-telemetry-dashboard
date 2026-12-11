"""Per-connection state, shared by the live stream and recorded sample exporter."""

from app.simulator import SENSORS, Simulator
from app.validation import REASONS, Validator

ONLINE_TTL = 5.0


class TelemetrySession:
    def __init__(self, device_count: int = 300, seed: int | None = None):
        self.simulator = Simulator(device_count, seed)
        self.validator = Validator()
        self.running = True
        self.last_seen: dict[str, float] = {}
        self.raw_total = 0
        self.accepted_total = 0
        self.rejected = dict.fromkeys(REASONS, 0)

    def configure(self, count: int) -> None:
        self.simulator.configure(count)
        active_ids = self.simulator.device_ids()
        self.last_seen = {k: v for k, v in self.last_seen.items() if k in active_ids}

    def tick(self, now: float) -> dict:
        raw = self.simulator.batch(now) if self.running else []
        result = self.validator.validate(raw, now)
        self.raw_total += len(raw)
        self.accepted_total += len(result.accepted)
        for reason, count in result.rejected.items():
            self.rejected[reason] += count
        for row in result.accepted:
            self.last_seen[row["device_id"]] = row["timestamp"]
        averages = {}
        online_by_sensor = dict.fromkeys(SENSORS, 0)
        for sensor in SENSORS:
            values = [row["value"] for row in result.accepted if row["sensor"] == sensor]
            averages[sensor] = round(sum(values) / len(values), 3) if values else None
        for device_id, timestamp in self.last_seen.items():
            if now - timestamp < ONLINE_TTL:
                sensor = tuple(SENSORS)[int(device_id.split("-")[1]) % 3]
                online_by_sensor[sensor] += 1
        return {
            "type": "telemetry",
            "timestamp": now,
            "running": self.running,
            "configured": self.simulator.device_count,
            "online": sum(online_by_sensor.values()),
            "online_by_sensor": online_by_sensor,
            "averages": averages,
            "accepted_per_tick": len(result.accepted),
            "raw_per_tick": len(raw),
            "raw_total": self.raw_total,
            "accepted_total": self.accepted_total,
            "rejected_total": sum(self.rejected.values()),
            "rejected": dict(self.rejected),
            "batch_rejected": result.rejected,
            "online_ttl_seconds": ONLINE_TTL,
        }
