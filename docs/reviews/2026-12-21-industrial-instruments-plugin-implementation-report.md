# Nexus N3 Industrial Instruments plugin implementation report

Catalogue entered the activity clean on `feature/industrial-plugin-modbus-tcp` at the reviewed revision `ab09cb5e804fb13494ff4ebf629a9b6bcbf9301d`. Tooling entered on the same feature branch at `26c1b5017dc5497840e2810fc95e9fae19058bd4`. The new package and this report are available for independent implementation review.

## WP03 device contract

The SDK sensor package `nexus-n3-sensor-industrial-instruments` 0.1.0 declares plugin ID `industrial-instruments`, the entry point `nexus_n3_sensor_industrial_instruments.sensor:IndustrialInstrumentSensor` and packaged `IndustrialInstrumentSpec.yaml`. Each instance selects `temperature` (degC), `power` (kW), `pressure` (bar) or `flow` (m3/h) through `MEASUREMENT_TYPE`. `request_sample()` performs an FC04 read from zero-based address 0 for two words, decodes a big-endian byte/word order Float32 with scale 1 and emits the selected SDK sample. Invalid words, protocol failures and nonfinite values yield an error event.

The plugin copies `observed_at_unix_ns` into the sample timestamp using `host_observation` provenance and includes timestamp and unit explicitly in sample CSV serialization. Tooling binds the logical address, supplies the polling rate and owns network addressing, transport, scheduling and capture. The package runtime dependency is the Nexus N3 Plugin SDK. [Plugin source and usage](../../sensors/nexus-n3-sensor-industrial-instruments/README.md)

## WP05 verification and review status

- All 14 industrial device-behaviour cases passed, covering selected units/types, asymmetric positive and negative values, zero, timestamp preservation and rejection of invalid input. The integrated Tooling fixture verified five attributed instruments sharing one endpoint.
- The standard Tooling `prepare` and dependency-complete `build` commands passed. The resulting wheel included its manifest, specification and sample code, loaded by its entry point and through the existing Tooling loader, and produced a correctly timestamped sample in an isolated installation with only the declared dependencies.
- Catalogue verification reported **43 passed and 2 failed**. The two failures reproduced on the untouched baseline. Core 2's parser accepts an extra byte that its test expects to reject. Movesense's root and packaged manifest versions differ. The external-HR tests passed with read-only Core source available and mocked transport. These failures limit the existing regression evidence for AC11.
- AC01, AC03 and the plugin's parts of AC02 and AC06 have local evidence. Human-led Pi validation, physical connection and rate evidence, and subsequent Core integration remain outstanding.

The [cross-repository report](../../../nexus-n3-plugin-tooling/docs/reviews/2026-12-21-industrial-plugin-modbus-tcp-implementation-report.md) records the verified commands, acquisition results, acceptance traceability and physical validation instructions.
