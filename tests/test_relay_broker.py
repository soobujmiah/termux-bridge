import unittest

from termux_bridge.relay import RelayRequest, create_request
from termux_bridge.relay_broker import DeviceIdentity, RelayBroker, RelayBrokerError


class Clock:
    def __init__(self, now=1000):
        self.now = now
    def __call__(self):
        return self.now


class RelayBrokerTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.broker = RelayBroker(clock=self.clock, max_pending_per_device=1, lease_seconds=10)
        self.identity = DeviceIdentity("phone-a", True)
        self.lease = self.broker.register_device(self.identity, owner_approved=True)
        self.broker.grant_client("phone-a", "chatgpt-app", {"bridge.inspect"}, owner_approved=True)

    def request(self, client="chatgpt-app"):
        return create_request(device_id="phone-a", client_id=client,
                              scope="bridge.inspect", tool="bridge.inspect",
                              clock=self.clock)

    def test_registration_requires_verified_identity_and_owner_approval(self):
        with self.assertRaises(RelayBrokerError):
            self.broker.register_device(DeviceIdentity("x", False), owner_approved=True)
        with self.assertRaises(RelayBrokerError):
            self.broker.register_device(DeviceIdentity("x", True), owner_approved=False)

    def test_enqueue_and_response_correlation(self):
        req = self.request()
        self.broker.enqueue(req, authenticated_client_id="chatgpt-app")
        delivered = self.broker.next_request(self.identity, self.lease.lease_id)
        self.assertEqual(delivered.request_id, req.request_id)
        self.broker.complete(self.identity, self.lease.lease_id, req.request_id, {"ok": True})
        self.assertEqual(self.broker.take_response(req.request_id, authenticated_client_id="chatgpt-app"), {"ok": True})

    def test_client_and_scope_isolation(self):
        with self.assertRaises(RelayBrokerError):
            self.broker.enqueue(self.request(), authenticated_client_id="other-client")
        self.broker.grant_client("phone-a", "other-client", {"bridge.inspect"}, owner_approved=True)
        req = self.request("other-client")
        self.broker.enqueue(req, authenticated_client_id="other-client")
        self.broker.next_request(self.identity, self.lease.lease_id)
        self.broker.complete(self.identity, self.lease.lease_id, req.request_id, {"secret": "x"})
        with self.assertRaises(RelayBrokerError):
            self.broker.take_response(req.request_id, authenticated_client_id="chatgpt-app")
        self.assertEqual(self.broker.take_response(req.request_id, authenticated_client_id="other-client"),
                         {"secret": "x"})

    def test_queue_capacity_includes_in_flight_requests(self):
        first = self.request()
        self.broker.enqueue(first, authenticated_client_id="chatgpt-app")
        self.broker.next_request(self.identity, self.lease.lease_id)
        with self.assertRaises(RelayBrokerError):
            self.broker.enqueue(self.request(), authenticated_client_id="chatgpt-app")

    def test_queue_is_bounded_and_duplicate_ids_rejected(self):
        req = self.request()
        self.broker.enqueue(req, authenticated_client_id="chatgpt-app")
        with self.assertRaises(RelayBrokerError):
            self.broker.enqueue(self.request(), authenticated_client_id="chatgpt-app")
        with self.assertRaises(RelayBrokerError):
            self.broker.enqueue(req, authenticated_client_id="chatgpt-app")

    def test_stale_lease_disconnects_and_fails_closed(self):
        req = self.request()
        self.broker.enqueue(req, authenticated_client_id="chatgpt-app")
        self.clock.now += 11
        with self.assertRaises(RelayBrokerError):
            self.broker.next_request(self.identity, self.lease.lease_id)
        self.assertEqual(self.broker.take_response(req.request_id, authenticated_client_id="chatgpt-app"),
                         {"ok": False, "error": "device_lease_expired"})

    def test_unregister_fails_queued_and_in_flight_requests(self):
        queued = self.request()
        self.broker.enqueue(queued, authenticated_client_id="chatgpt-app")
        self.broker.unregister_device(self.identity, self.lease.lease_id)
        self.assertEqual(self.broker.take_response(queued.request_id, authenticated_client_id="chatgpt-app"),
                         {"ok": False, "error": "device_disconnected"})

    def test_disconnect_fails_already_dequeued_request(self):
        req = self.request()
        self.broker.enqueue(req, authenticated_client_id="chatgpt-app")
        self.broker.next_request(self.identity, self.lease.lease_id)
        self.broker.unregister_device(self.identity, self.lease.lease_id)
        self.assertEqual(self.broker.take_response(req.request_id, authenticated_client_id="chatgpt-app"),
                         {"ok": False, "error": "device_disconnected"})

    def test_broker_revalidates_request_object_scope(self):
        forged = RelayRequest("id", "phone-a", 1000, 1030, "chatgpt-app",
                              "filesystem.write", "bridge.inspect", "nonce", {})
        with self.assertRaises(RelayBrokerError):
            self.broker.enqueue(forged, authenticated_client_id="chatgpt-app")

    def test_response_size_is_bounded(self):
        req = self.request()
        self.broker.enqueue(req, authenticated_client_id="chatgpt-app")
        self.broker.next_request(self.identity, self.lease.lease_id)
        oversized = {"items": ["x" * 50000 for _ in range(22)]}
        with self.assertRaises(RelayBrokerError):
            self.broker.complete(self.identity, self.lease.lease_id, req.request_id, oversized)


    def test_request_id_cannot_be_replayed_after_response_consumed(self):
        req = self.request()
        self.broker.enqueue(req, authenticated_client_id="chatgpt-app")
        self.broker.next_request(self.identity, self.lease.lease_id)
        self.broker.complete(self.identity, self.lease.lease_id, req.request_id, {"ok": True})
        self.broker.take_response(req.request_id, authenticated_client_id="chatgpt-app")
        with self.assertRaises(RelayBrokerError):
            self.broker.enqueue(req, authenticated_client_id="chatgpt-app")

    def test_broker_rejects_expired_or_malformed_request_envelopes(self):
        expired = self.request()
        self.clock.now += 61
        with self.assertRaises(RelayBrokerError):
            self.broker.enqueue(expired, authenticated_client_id="chatgpt-app")


    def test_response_is_detached_from_mutable_caller_data(self):
        req = self.request()
        self.broker.enqueue(req, authenticated_client_id="chatgpt-app")
        self.broker.next_request(self.identity, self.lease.lease_id)
        response = {"value": "original"}
        self.broker.complete(self.identity, self.lease.lease_id, req.request_id, response)
        response["value"] = "mutated"
        self.assertEqual(self.broker.take_response(req.request_id, authenticated_client_id="chatgpt-app"),
                         {"value": "original"})


    def test_truthy_non_boolean_approval_and_device_proof_are_rejected(self):
        with self.assertRaises(RelayBrokerError):
            self.broker.register_device(DeviceIdentity("spoof", "true"), owner_approved=True)
        with self.assertRaises(RelayBrokerError):
            self.broker.register_device(DeviceIdentity("spoof", True), owner_approved="yes")
        with self.assertRaises(RelayBrokerError):
            self.broker.grant_client("phone-a", "other", {"bridge.inspect"}, owner_approved=1)


    def test_global_device_and_pending_limits_are_enforced(self):
        device_limited = RelayBroker(clock=self.clock, max_registered_devices=1,
                                     max_pending_total=2, max_pending_per_device=2)
        device_limited.register_device(DeviceIdentity("one", True), owner_approved=True)
        with self.assertRaises(RelayBrokerError):
            device_limited.register_device(DeviceIdentity("two", True), owner_approved=True)

        global_limited = RelayBroker(clock=self.clock, max_pending_total=1,
                                     max_pending_per_device=2)
        global_limited.register_device(DeviceIdentity("one", True), owner_approved=True)
        global_limited.register_device(DeviceIdentity("two", True), owner_approved=True)
        global_limited.grant_client("one", "client", {"bridge.inspect"}, owner_approved=True)
        global_limited.grant_client("two", "client", {"bridge.inspect"}, owner_approved=True)
        first = create_request(device_id="one", client_id="client", scope="bridge.inspect",
                               tool="bridge.inspect", clock=self.clock)
        second = create_request(device_id="two", client_id="client", scope="bridge.inspect",
                                tool="bridge.inspect", clock=self.clock)
        global_limited.enqueue(first, authenticated_client_id="client")
        with self.assertRaises(RelayBrokerError):
            global_limited.enqueue(second, authenticated_client_id="client")


    def test_client_revocation_requires_owner_approval_and_cancels_inflight(self):
        req = self.request()
        self.broker.enqueue(req, authenticated_client_id="chatgpt-app")
        self.broker.next_request(self.identity, self.lease.lease_id)
        with self.assertRaises(RelayBrokerError):
            self.broker.revoke_client("phone-a", "chatgpt-app", owner_approved=False)
        self.broker.revoke_client("phone-a", "chatgpt-app", owner_approved=True)
        self.assertEqual(self.broker.take_response(req.request_id, authenticated_client_id="chatgpt-app"),
                         {"ok": False, "error": "client_revoked"})
        with self.assertRaises(RelayBrokerError):
            self.broker.complete(self.identity, self.lease.lease_id, req.request_id, {"ok": True})

    def test_heartbeat_renews_lease(self):
        self.clock.now += 8
        renewed = self.broker.heartbeat(self.identity, self.lease.lease_id)
        self.assertEqual(renewed.expires_at, 1018)


if __name__ == "__main__":
    unittest.main()
