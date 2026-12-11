import json
from pathlib import Path

from app.stream import TelemetrySession


def test_stopped_stream_ages_online_to_zero_and_keeps_heartbeat():
    session = TelemetrySession(seed=42)
    first = session.tick(100)
    assert first["online"] > 0
    session.running = False
    recent = session.tick(104)
    expired = session.tick(105)
    assert recent["online"] == first["online"]
    assert expired["online"] == 0
    assert expired["raw_per_tick"] == 0
    assert all(v is None for v in expired["averages"].values())
    assert expired["raw_total"] == first["raw_total"]
    session.running = True
    assert session.tick(106)["online"] > 0


def test_totals_and_shrinking_fleet():
    session = TelemetrySession(1000, seed=10)
    session.tick(100)
    session.configure(12)
    frame = session.tick(101)
    assert frame["online"] <= frame["configured"] == 12
    assert frame["raw_total"] == frame["accepted_total"] + frame["rejected_total"]
    assert frame["online"] == sum(frame["online_by_sensor"].values())
    assert len(session.last_seen) <= 12


def test_bundled_sample_is_a_real_deterministic_export():
    path = Path(__file__).resolve().parents[1] / "web" / "sample.json"
    sample = json.loads(path.read_text(encoding="utf-8"))
    assert sample["interval_ms"] == 1000
    assert len(sample["frames"]) == 60
    session = TelemetrySession(seed=42)
    for index, frame in enumerate(sample["frames"]):
        session.running = not 38 <= index < 47
        assert frame == session.tick(1_780_000_000.0 + index)
    assert sample["frames"][43]["online"] == 0
