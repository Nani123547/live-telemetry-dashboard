import pytest

from app.simulator import SENSORS, Simulator


def test_seed_and_complete_fault_free_batch():
    first = Simulator(300, seed=7).batch(100.0, inject_faults=False)
    second = Simulator(300, seed=7).batch(100.0, inject_faults=False)
    assert first == second
    assert len(first) == 300
    assert len({row["device_id"] for row in first}) == 300
    assert len({row["event_id"] for row in first}) == 300
    assert {row["sensor"] for row in first} == set(SENSORS)
    for row in first:
        spec = SENSORS[row["sensor"]]
        assert spec["min"] <= row["value"] <= spec["max"]


@pytest.mark.parametrize("count", [0, -1, 1001, True, 2.5, "300"])
def test_invalid_counts(count):
    with pytest.raises(ValueError):
        Simulator(count)


def test_reconfigure_and_sequences_do_not_reset():
    simulator = Simulator(3, seed=1)
    first = simulator.batch(100, inject_faults=False)
    simulator.configure(9)
    second = simulator.batch(101, inject_faults=False)
    assert len(second) == 9
    assert {r["event_id"] for r in first}.isdisjoint(r["event_id"] for r in second)


def test_quiet_devices_return_after_outage():
    simulator = Simulator(100, seed=3)
    sizes = [len(simulator.batch(t, inject_faults=False)) for t in range(1, 34)]
    assert sizes[18] == 100
    assert sizes[19:31] == [80] * 12
    assert sizes[31] == 100


def test_seeded_faults_include_all_categories():
    rows = Simulator(1000, seed=42).batch(100)
    assert any(r["value"] is None for r in rows)
    assert any(r["timestamp"] == 70 for r in rows)
    assert any(r["value"] is not None and r["value"] > SENSORS[r["sensor"]]["max"] for r in rows)
    assert len({r["event_id"] for r in rows}) < len(rows)
