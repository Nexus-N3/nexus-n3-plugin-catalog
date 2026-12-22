"""Measurement samples with host receipt time in UTC Unix nanoseconds."""

from dataclasses import dataclass
from typing import ClassVar

from nexus_n3_plugin_sdk.samples.base import SensorSample


@dataclass(frozen=True)
class IndustrialSample(SensorSample):
    value: float
    unit: ClassVar[str]

    @classmethod
    def csv_header(cls) -> list[str]:
        return ["value", "unit", "observed_at_unix_ns", "timestamp_source"]

    def to_csv_row(self) -> list[object]:
        return [self.value, self.unit, self.timestamp, self.declared_timestamp_source]


class TemperatureSample(IndustrialSample):
    sample_type = "temperature"
    unit = "degC"


class PowerSample(IndustrialSample):
    sample_type = "power"
    unit = "kW"


class PressureSample(IndustrialSample):
    sample_type = "pressure"
    unit = "bar"


class FlowSample(IndustrialSample):
    sample_type = "flow"
    unit = "m3/h"
