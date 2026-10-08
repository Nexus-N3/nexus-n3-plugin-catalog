from __future__ import annotations

import asyncio
from types import SimpleNamespace

from nexus_n3_sensor_core_2.sensor import Core2Sensor


class FakeAdapter:
    def __init__(self):
        self.notify_calls = []
        self.unset_notify_calls = []

    async def set_notify_callback(self, client, uuid, callback, **kwargs):
        self.notify_calls.append((client, uuid, callback, kwargs))

    async def unset_notify_callback(self, client, uuid):
        self.unset_notify_calls.append((client, uuid))


def heart_rate_payload(value):
    return SimpleNamespace(
        schema="hr",
        output_name="hr",
        payload=SimpleNamespace(heart_rate=value),
    )


def test_consume_input_before_start_stores_pending_hr_without_writing():
    sensor = Core2Sensor()
    writes = []

    async def set_external_heart_rate(bpm):
        writes.append(bpm)
        return True

    sensor._set_external_heart_rate = set_external_heart_rate

    async def scenario():
        assert await sensor.consume_input("movesense", heart_rate_payload(72))

    asyncio.run(scenario())

    assert writes == []
    assert sensor._pending_heart_rate == 72


def test_consume_input_while_streaming_writes_external_hr():
    sensor = Core2Sensor()
    adapter = FakeAdapter()
    writes = []

    async def set_external_heart_rate(bpm):
        writes.append(bpm)
        return True

    sensor._set_external_heart_rate = set_external_heart_rate

    async def scenario():
        await sensor.start_stream(adapter)
        assert await sensor.consume_input("movesense", heart_rate_payload(73))

    asyncio.run(scenario())

    assert writes == [73]
    assert sensor._pending_heart_rate is None


def test_consume_input_during_stop_does_not_generate_another_write():
    sensor = Core2Sensor()
    adapter = FakeAdapter()
    disable_started = asyncio.Event()
    allow_disable_to_finish = asyncio.Event()
    writes = []

    async def set_external_heart_rate(bpm):
        writes.append(bpm)
        if bpm is None:
            disable_started.set()
            await allow_disable_to_finish.wait()
        return True

    sensor._set_external_heart_rate = set_external_heart_rate

    async def scenario():
        await sensor.start_stream(adapter)
        sensor._external_hr_active = True

        stop_task = asyncio.create_task(sensor.stop_stream(adapter))
        await disable_started.wait()

        assert await sensor.consume_input("movesense", heart_rate_payload(74))
        assert writes == [None]

        allow_disable_to_finish.set()
        await stop_task

    asyncio.run(scenario())

    assert sensor._pending_heart_rate == 74


def test_pending_hr_is_applied_on_next_start():
    sensor = Core2Sensor()
    adapter = FakeAdapter()
    writes = []

    async def set_external_heart_rate(bpm):
        writes.append(bpm)
        return True

    sensor._set_external_heart_rate = set_external_heart_rate

    async def scenario():
        assert await sensor.consume_input("movesense", heart_rate_payload(75))
        await sensor.start_stream(adapter)

    asyncio.run(scenario())

    assert writes == [75]
    assert sensor._pending_heart_rate is None


def test_unsuccessful_hr_write_skips_indication_wait_and_next_update_succeeds():
    from unittest.mock import Mock

    sensor = Core2Sensor()
    sensor.address = "CORE"
    sensor.transport_client = "CORE"
    calls = []
    class WriteAdapter(FakeAdapter):
        async def write(self, client, uuid, payload, *, best_effort=False):
            calls.append((payload, best_effort))
            if len(calls) == 1:
                return False
            sensor.on_control_point_packet(uuid, bytes([0x80, 0x13, 0x01]))
            return True
    adapter = WriteAdapter()
    wait = Mock(wraps=sensor._control_point_response_event.wait)
    sensor._control_point_response_event.wait = wait
    async def scenario():
        await sensor.start_stream(adapter)
        assert not await sensor.consume_input("movesense", heart_rate_payload(102))
        wait.assert_not_called()
        assert not sensor._external_hr_active
        assert await sensor.consume_input("movesense", heart_rate_payload(103))
        assert sensor._external_hr_active
    asyncio.run(scenario())
    assert calls == [(b"\x13\x66", True), (b"\x13\x67", True)]
    wait.assert_called_once()


def test_hr_gateway_timeout_preserves_other_sensor_and_next_hr(monkeypatch):
    """Exercise CORE with the real gateway adapter/client in a Core-enabled environment."""
    import pytest
    from unittest.mock import Mock

    pytest.importorskip("nexus_n3")
    from nexus_n3.sensor_manager.adapters.gateway_ble_adapter import GatewayBLEAdapter
    from nexus_n3.sensor_manager.ble_runtime_config import BLERuntimeConfig

    adapter = GatewayBLEAdapter()
    adapter.ble_runtime_config = BLERuntimeConfig(backend="gateway", gateway_write_timeout_s=.001)
    client = adapter.gateway_client
    fail = Mock()
    recover = Mock()
    monkeypatch.setattr(client, "_handle_transport_failure", fail)
    monkeypatch.setattr(client, "_recover_transport", recover)
    sensor = Core2Sensor()
    sensor.address = "CORE"
    sensor.transport_client = adapter.create_transport_client("CORE")
    sensor.transport_client.is_connected = True
    sensor._adapter = adapter
    sensor._external_hr_forwarding_enabled = True
    sensor._control_point_notify_enabled = True
    other = adapter.create_transport_client("DOT")
    other.is_connected = True
    notifications = []
    other.notify_callbacks["measurement"] = lambda uuid, data, timing: notifications.append(data)
    other.disconnected_callback = Mock()
    wait = Mock(wraps=sensor._control_point_response_event.wait)
    sensor._control_point_response_event.wait = wait
    sent = []
    def send(msg):
        sent.append(msg)
        client._route_json({
            "type": "notification", "address": "DOT",
            "characteristic_uuid": "measurement", "payload_hex": "01",
        })
        if len(sent) == 2:
            client._route_json({"type": "write_complete", "request_id": msg["request_id"]})
            sensor.on_control_point_packet("uuid", bytes([0x80, 0x13, 0x01]))
    monkeypatch.setattr(client, "send", send)
    async def scenario():
        assert not await sensor.consume_input("movesense", heart_rate_payload(102))
        wait.assert_not_called()
        assert client.pending_requests == {}
        assert other.is_connected
        assert await sensor.consume_input("movesense", heart_rate_payload(103))
    asyncio.run(scenario())
    assert [msg["payload_hex"] for msg in sent] == ["1366", "1367"]
    assert all(msg["without_response"] is False for msg in sent)
    assert notifications == [b"\x01", b"\x01"]
    assert client.pending_requests == {}
    other.disconnected_callback.assert_not_called()
    fail.assert_not_called()
    recover.assert_not_called()
