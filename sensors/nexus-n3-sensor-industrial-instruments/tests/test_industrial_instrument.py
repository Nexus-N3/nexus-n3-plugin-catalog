import asyncio
from unittest.mock import AsyncMock

import pytest

from nexus_n3_sensor_industrial_instruments import IndustrialInstrumentSensor


OBSERVED_AT = 1_798_000_000_123_456_789


def acquire(selection, *, registers=None, timestamp=OBSERVED_AT, failure=None):
    sensor = IndustrialInstrumentSensor()
    sensor.address = "fixture-instrument"
    sensor.attributes.update(MEASUREMENT_TYPE=selection, SAMPLING_RATE=2.5)
    handle = object()
    sensor.set_transport_client(handle)
    samples, errors = [], []
    sensor.register_listener("on_data", samples.append)
    sensor.register_listener("on_error", errors.append)
    adapter = AsyncMock()
    adapter.read_input_registers.side_effect = failure
    adapter.read_input_registers.return_value = {
        "registers": registers,
        "observed_at_unix_ns": timestamp,
    }
    asyncio.run(sensor.request_sample(adapter))
    adapter.read_input_registers.assert_awaited_once_with(handle, address=0, count=2)
    return samples, errors


@pytest.mark.parametrize(
    ("selection", "words", "expected", "unit"),
    [
        ("temperature", [0x4145, 0x70A4], 12.34, "degC"),
        ("power", [0xC145, 0x70A4], -12.34, "kW"),
        ("pressure", [0, 0], 0, "bar"),
        ("flow", [0x3F80, 0], 1, "m3/h"),
    ],
)
def test_selected_measurement_and_timestamp(selection, words, expected, unit):
    samples, errors = acquire(selection, registers=words)
    assert not errors
    sample, = samples
    assert sample.sample_type == selection
    assert sample.unit == unit
    assert sample.value == pytest.approx(expected)
    assert sample.address == "fixture-instrument"
    assert sample.sampling_rate == 2.5
    assert sample.timestamp == OBSERVED_AT
    assert sample.declared_timestamp_source == "host_observation"
    assert dict(zip(sample.csv_header(), sample.to_csv_row())) == {
        "value": pytest.approx(expected), "unit": unit,
        "observed_at_unix_ns": OBSERVED_AT, "timestamp_source": "host_observation",
    }


@pytest.mark.parametrize(
    ("words", "timestamp", "failure"),
    [
        ([0x7FC0, 0], OBSERVED_AT, None),
        ([0x7F80, 0], OBSERVED_AT, None),
        ([0], OBSERVED_AT, None),
        ([0, 0, 0], OBSERVED_AT, None),
        ([False, 0], OBSERVED_AT, None),
        ([65536, 0], OBSERVED_AT, None),
        ([-1, 0], OBSERVED_AT, None),
        ([0.0, 0], OBSERVED_AT, None),
        ([0, 0], True, None),
        (None, OBSERVED_AT, OSError("protocol error")),
    ],
)
def test_invalid_result_only_emits_error(words, timestamp, failure):
    samples, errors = acquire("temperature", registers=words, timestamp=timestamp, failure=failure)
    assert not samples
    error, = errors
    assert error["ERROR"]
    assert error["address"] == "fixture-instrument"
