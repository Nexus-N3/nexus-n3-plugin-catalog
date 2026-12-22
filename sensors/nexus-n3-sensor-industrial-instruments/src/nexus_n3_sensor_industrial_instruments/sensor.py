"""Device operations for the supported Industrial Instruments measurements."""

import math
import struct

from nexus_n3_plugin_sdk.sensor_base import SensorBase
from nexus_n3_plugin_sdk.types.sensors import SensorType

from .samples import FlowSample, PowerSample, PressureSample, TemperatureSample


_MEASUREMENTS = {
    cls.sample_type: cls
    for cls in (TemperatureSample, PowerSample, PressureSample, FlowSample)
}


class IndustrialInstrumentSensor(SensorBase):
    sensor_type = SensorType("Nexus N3 Industrial Instruments", 9000)
    SPEC_PATH = "IndustrialInstrumentSpec.yaml"

    def __init__(self, sensor=None):
        super().__init__(self.sensor_type, self.load_raw_spec())

    async def request_sample(self, adapter) -> None:
        try:
            sample_class = _MEASUREMENTS[self.attributes["MEASUREMENT_TYPE"]]
            result = await adapter.read_input_registers(self.transport_client, address=0, count=2)
            words = result["registers"]
            if not isinstance(words, list) or len(words) != 2 or any(
                type(word) is not int or not 0 <= word <= 65535 for word in words
            ):
                raise ValueError("Expected two unsigned 16-bit input registers")
            value, = struct.unpack(">f", struct.pack(">HH", *words))
            if not math.isfinite(value):
                raise ValueError("Nonfinite Float32 measurement")
            observed_at = result["observed_at_unix_ns"]
            if type(observed_at) is not int:
                raise ValueError("Expected integer host receipt time in Unix nanoseconds")
        except Exception as exc:
            self._emit("on_error", {"ERROR": str(exc), "address": self.address})
            return

        self._emit(
            "on_data",
            sample_class(
                timestamp=observed_at,
                sensor_type=self.name,
                address=self.address,
                location=self.location,
                sampling_rate=self.attributes["SAMPLING_RATE"],
                value=value,
                declared_timestamp_source="host_observation",
            ),
        )
