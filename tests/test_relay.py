import json
import unittest

from termux_bridge.relay import (
    RelayProtocolError,
    create_request,
    decode_request,
)


class FakeClock:
    def __init__(self, now=1000):
        self.now = now

    def __call__(self):
        return self.now


class RelayEnvelopeTests(unittest.TestCase):
    def test_round_trip_binds_device_client_tool_and_scope(self):
        clock = FakeClock()
        request = create_request(
            device_id="device-a", client_id="client-a",
            scope="bridge.inspect", tool="bridge.inspect",
            arguments={}, ttl_seconds=30, clock=clock,
        )
        decoded = decode_request(
            request.encode(), expected_device_id="device-a", clock=clock
        )
        self.assertEqual(decoded.request_id, request.request_id)
        self.assertEqual(decoded.client_id, "client-a")
        self.assertEqual(decoded.tool, "bridge.inspect")

    def test_wrong_device_and_scope_mismatch_are_rejected(self):
        clock = FakeClock()
        request = create_request(
            device_id="device-a", client_id="client-a",
            scope="bridge.inspect", tool="bridge.inspect", clock=clock,
        )
        with self.assertRaises(RelayProtocolError):
            decode_request(request.encode(), expected_device_id="device-b", clock=clock)
        data = request.to_dict()
        data["scope"] = "filesystem.write"
        with self.assertRaises(RelayProtocolError):
            decode_request(json.dumps(data).encode(), expected_device_id="device-a", clock=clock)

    def test_expired_future_and_overlong_requests_are_rejected(self):
        clock = FakeClock()
        request = create_request(
            device_id="device-a", client_id="client-a",
            scope="bridge.inspect", tool="bridge.inspect", clock=clock,
        )
        clock.now += 61
        with self.assertRaises(RelayProtocolError):
            decode_request(request.encode(), expected_device_id="device-a", clock=clock)
        with self.assertRaises(RelayProtocolError):
            create_request(
                device_id="device-a", client_id="client-a",
                scope="bridge.inspect", tool="bridge.inspect",
                ttl_seconds=121, clock=clock,
            )

    def test_rejects_unknown_fields_malformed_json_and_oversized_frame(self):
        clock = FakeClock()
        request = create_request(
            device_id="device-a", client_id="client-a",
            scope="bridge.inspect", tool="bridge.inspect", clock=clock,
        )
        data = request.to_dict()
        data["admin"] = True
        with self.assertRaises(RelayProtocolError):
            decode_request(json.dumps(data).encode(), expected_device_id="device-a", clock=clock)
        with self.assertRaises(RelayProtocolError):
            decode_request(b"not-json", expected_device_id="device-a", clock=clock)
        with self.assertRaises(RelayProtocolError):
            decode_request(request.encode(), expected_device_id="device-a", clock=clock, max_bytes=8)

    def test_rejects_non_json_and_deep_argument_values(self):
        clock = FakeClock()
        with self.assertRaises(RelayProtocolError):
            create_request(
                device_id="device-a", client_id="client-a",
                scope="bridge.inspect", tool="bridge.inspect",
                arguments={"bad": object()}, clock=clock,
            )
        nested = {}
        cursor = nested
        for _ in range(18):
            cursor["x"] = {}
            cursor = cursor["x"]
        with self.assertRaises(RelayProtocolError):
            create_request(
                device_id="device-a", client_id="client-a",
                scope="bridge.inspect", tool="bridge.inspect",
                arguments=nested, clock=clock,
            )

    def test_only_allowlisted_tools_can_be_encoded(self):
        with self.assertRaises(RelayProtocolError):
            create_request(
                device_id="device-a", client_id="client-a",
                scope="shell", tool="bridge.shell",
            )


    def test_rejects_duplicate_keys_non_finite_numbers_and_boolean_timestamps(self):
        clock = FakeClock()
        request = create_request(
            device_id="device-a", client_id="client-a",
            scope="bridge.inspect", tool="bridge.inspect", clock=clock,
        )
        raw = request.encode().decode()
        duplicate = raw.replace('"protocol":', '"protocol":"termux-bridge-relay/1","protocol":', 1)
        with self.assertRaises(RelayProtocolError):
            decode_request(duplicate.encode(), expected_device_id="device-a", clock=clock)
        data = request.to_dict()
        data["arguments"] = {"bad": float("nan")}
        with self.assertRaises(RelayProtocolError):
            request_with_bad_number = json.dumps(data).encode()
            decode_request(request_with_bad_number, expected_device_id="device-a", clock=clock)
        data = request.to_dict()
        data["issued_at"] = True
        with self.assertRaises(RelayProtocolError):
            decode_request(json.dumps(data).encode(), expected_device_id="device-a", clock=clock)


if __name__ == "__main__":
    unittest.main()
