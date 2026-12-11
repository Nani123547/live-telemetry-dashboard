"""Record 60 deterministic synthetic ticks without waiting a real minute."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.stream import TelemetrySession  # noqa: E402


def main() -> None:
    session = TelemetrySession(seed=42)
    frames = []
    for second in range(60):
        session.running = not 38 <= second < 47
        frames.append(session.tick(1_780_000_000.0 + second))
    sample = {
        "schema_version": 1,
        "description": "Recorded synthetic simulator output; seed 42, 300 devices, 60 ticks. Not a benchmark.",
        "interval_ms": 1000,
        "frames": frames,
    }
    target = ROOT / "web" / "sample.json"
    target.write_text(json.dumps(sample, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"Recorded {len(frames)} synthetic frames to {target}")


if __name__ == "__main__":
    main()
