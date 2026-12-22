# Nexus N3 Industrial Instruments

The `industrial-instruments` sensor plugin acquires one selected measurement per instance via `request_sample(adapter)`. Set `MEASUREMENT_TYPE` to `temperature` (degC), `power` (kW), `pressure` (bar) or `flow` (m3/h). Each definition reads two input registers with FC04 from zero-based address 0 and interprets them as IEEE754 Float32 with big-endian bytes and words and scale 1. Failed reads, invalid words and nonfinite values emit an error.

The application assigns the sensor address, configures `SAMPLING_RATE` in Hz, binds the transport handle, and calls the plugin on its polling schedule. The adapter returns a mapping with `registers` and `observed_at_unix_ns`. The plugin copies the supplied UTC Unix nanosecond host receipt time into `timestamp` with `declared_timestamp_source=host_observation`. The timestamp describes observation by the host. The instrument supplies no source timestamp or timing accuracy guarantee.

Use the existing Nexus N3 Plugin Tooling `prepare`, `build` and configured sensor harness commands. See the [Tooling acquisition guide](https://github.com/Nexus-N3/nexus-n3-plugin-tooling/blob/feature/industrial-plugin-modbus-tcp/docs/industrial-instruments-acquisition.md) for the corresponding environment and acquisition steps. Core integration requires subsequent host-side polling and Modbus register-read support.
