import math

import pytest

from app.validation import Validator


def reading(event_id="one", **changes):
    return {
        "event_id": event_id,
        "device_id": "device-0000",
        "sensor": "temperature",
        "timestamp": 100.0,
        "value": 25.0,
        **changes,
    }


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"value": None}, "missing"),
        ({"value": math.nan}, "missing"),
        ({"value": "broken"}, "missing"),
        ({"device_id": ""}, "missing"),
        ({"sensor": "unknown"}, "missing"),
        ({"timestamp": None}, "missing"),
        ({"value": 126}, "out_of_range"),
        ({"value": -41}, "out_of_range"),
        ({"value": math.inf}, "out_of_range"),
        ({"timestamp": 89.9}, "late"),
        ({"timestamp": 102.1}, "late"),
        ({"timestamp": math.inf}, "late"),
    ],
)
def test_rejection_rule(changes, reason):
    result = Validator().validate([reading(**changes)], now=100)
    assert not result.accepted
    assert result.rejected[reason] == 1
    assert sum(result.rejected.values()) == 1


@pytest.mark.parametrize(
    ("sensor", "value"),
    [
        ("temperature", -40),
        ("temperature", 125),
        ("vibration", 0),
        ("vibration", 50),
        ("pressure", 80),
        ("pressure", 1200),
    ],
)
def test_sensor_boundaries_are_inclusive(sensor, value):
    result = Validator().validate([reading(sensor=sensor, value=value)], 100)
    assert len(result.accepted) == 1


def test_missing_column_and_empty_input():
    validator = Validator()
    assert validator.validate([], 100).accepted == []
    row = reading()
    del row["device_id"]
    assert validator.validate([row], 100).rejected["missing"] == 1


def test_duplicate_in_same_batch_and_previous_batch():
    validator = Validator()
    result = validator.validate([reading(), reading()], 100)
    assert len(result.accepted) == 1
    assert result.rejected["duplicated"] == 1
    assert validator.validate([reading()], 101).rejected["duplicated"] == 1


def test_priority_and_accounting():
    rows = [
        reading(value=None, timestamp=0),
        reading("two"),
        reading("two", timestamp=0),
        reading("three", value=300),
        reading("four", timestamp=0),
    ]
    result = Validator().validate(rows, 100)
    assert result.rejected == {"missing": 1, "out_of_range": 1, "duplicated": 1, "late": 1}
    assert len(result.accepted) + sum(result.rejected.values()) == len(rows)


def test_bounded_dedupe_eviction_is_explicit():
    validator = Validator(dedupe_capacity=2)
    for event_id in ("one", "two", "three"):
        validator.validate([reading(event_id)], 100)
    assert len(validator.seen) == len(validator.order) == 2
    assert len(validator.validate([reading("one")], 100).accepted) == 1


def test_age_and_future_boundaries():
    rows = [reading(timestamp=90), reading("two", timestamp=102)]
    assert len(Validator().validate(rows, 100).accepted) == 2


def test_validator_does_not_mutate_input():
    row = reading(value="25")
    assert Validator().validate([row], 100).accepted[0]["value"] == 25
    assert row["value"] == "25"
