import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from termux_bridge.device_agent import (
    DevicePollingAgent, DeviceAgentError, HttpsRelayTransport,
)
from termux_bridge.grants import DurableClientGrantStore
from termux_bridge.relay import create_request
from termux_bridge.replay_ledger import DurableReplayLedger


class FakeKeyStore:
    alias = "test-device-key"

    def sign(self, payload, *, require_secure_hardware=True):
        self.last_payload = payload
        return b"test-signature"


class FakeCore:
    def __init__(self):
        self.calls = []

    def list_tools(self):
        return [{"name": "bridge.inspect"}, {"name": "bridge.policy.preview"}]

    def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return {"ok": True, "data": {"value": "device-result"}}


class FakeTransport:
    def __init__(self, envelope):
        self.envelope = envelope
        self.responses = []

    def post_json(self, path, payload):
        if path.endswith("/poll"):
            self.poll_payload = payload
            return {"request": self.envelope}
        self.responses.append((path, payload))
        return {"accepted": True}


class DevicePollingAgentTests(unittest.TestCase):
    def make_request(self, *, now=1000):
        return create_request(
            device_id="device-a",
            client_id="client-a",
            scope="bridge.inspect",
            tool="bridge.inspect",
            arguments={},
            ttl_seconds=60,
            clock=lambda: now,
        )

    def make_agent(self, directory, envelope, *, granted=True):
        root = Path(directory)
        grants = DurableClientGrantStore(root / "state.sqlite3", clock=lambda: 1000)
        ledger = DurableReplayLedger(root / "state.sqlite3", clock=lambda: 1000)
        if granted:
            grants.grant("client-a", ["bridge.inspect"])
        core = FakeCore()
        transport = FakeTransport(envelope)
        agent = DevicePollingAgent(
            device_id="device-a", core=core, keystore=FakeKeyStore(),
            grants=grants, replay_ledger=ledger, transport=transport,
            clock=lambda: 1000,
        )
        return agent, core, transport, grants, ledger

    def test_poll_dispatches_only_owner_granted_tool_and_signs_response(self):
        with tempfile.TemporaryDirectory() as directory:
            request = self.make_request()
            agent, core, transport, grants, ledger = self.make_agent(
                directory, request.to_dict()
            )
            try:
                result = agent.poll_once()
                self.assertEqual(result.status, "completed")
                self.assertEqual(core.calls, [("bridge.inspect", {})])
                self.assertEqual(len(transport.responses), 1)
                response = transport.responses[0][1]
                self.assertEqual(response["request_id"], request.request_id)
                self.assertTrue(response["signature"])
                self.assertEqual(ledger.get(request.request_id).status, "completed")
                self.assertEqual(transport.poll_payload["device_id"], "device-a")
                self.assertTrue(transport.poll_payload["signature"])
            finally:
                grants.close()
                ledger.close()

    def test_duplicate_delivery_is_never_dispatched_twice(self):
        with tempfile.TemporaryDirectory() as directory:
            request = self.make_request()
            agent, core, transport, grants, ledger = self.make_agent(
                directory, request.to_dict()
            )
            try:
                self.assertEqual(agent.poll_once().status, "completed")
                self.assertEqual(agent.poll_once().status, "replay_rejected")
                self.assertEqual(len(core.calls), 1)
            finally:
                grants.close()
                ledger.close()

    def test_unapproved_client_request_is_rejected_without_dispatch(self):
        with tempfile.TemporaryDirectory() as directory:
            request = self.make_request()
            agent, core, transport, grants, ledger = self.make_agent(
                directory, request.to_dict(), granted=False
            )
            try:
                result = agent.poll_once()
                self.assertEqual(result.status, "rejected")
                self.assertEqual(core.calls, [])
                self.assertEqual(ledger.get(request.request_id).status, "rejected")
            finally:
                grants.close()
                ledger.close()

    def test_device_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            request = self.make_request().to_dict()
            request["device_id"] = "another-device"
            agent, core, transport, grants, ledger = self.make_agent(directory, request)
            try:
                with self.assertRaises(DeviceAgentError):
                    agent.poll_once()
                self.assertEqual(core.calls, [])
            finally:
                grants.close()
                ledger.close()

    def test_terminal_capability_cannot_be_invoked_when_not_advertised(self):
        request = create_request(
            device_id="device-a", client_id="client-a",
            scope="bridge.terminal.execute", tool="bridge.terminal.execute",
            arguments={"command": "id"}, clock=lambda: 1000,
        )
        with tempfile.TemporaryDirectory() as directory:
            agent, core, transport, grants, ledger = self.make_agent(
                directory, request.to_dict()
            )
            grants.grant("client-a", ["bridge.terminal.execute"])
            try:
                result = agent.poll_once()
                self.assertEqual(result.status, "rejected")
                self.assertEqual(core.calls, [])
            finally:
                grants.close()
                ledger.close()


    def test_device_agent_integrates_with_durable_relay_store(self):
        from termux_bridge.relay_store import RelayQueue

        class StoreTransport:
            def __init__(self, store):
                self.store = store
            def post_json(self, path, payload):
                if path.endswith("/poll"):
                    device_id = path.split("/")[-2]
                    return self.store.poll(device_id, payload)
                if path.endswith("/responses"):
                    device_id = path.split("/")[-2]
                    return self.store.accept_response(device_id, payload)
                raise AssertionError("unexpected relay path")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = RelayQueue(
                root / "relay.sqlite3",
                signature_verifier=lambda jwk, message, signature: signature == b"test-signature",
                clock=lambda: 1000,
            )
            public_jwk = {
                "kty": "EC", "crv": "P-256",
                "x": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
                "y": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
                "alg": "ES256", "use": "sig",
            }
            device_id = hashlib.sha256(
                json.dumps(public_jwk, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            store.register_device(device_id, public_jwk)
            store.grant_client("client-a", ["bridge.inspect"], device_id=device_id)
            envelope = store.enqueue(
                device_id=device_id, client_id="client-a",
                tool="bridge.inspect", arguments={},
            )
            grants = DurableClientGrantStore(root / "device.sqlite3", clock=lambda: 1000)
            ledger = DurableReplayLedger(root / "device.sqlite3", clock=lambda: 1000)
            grants.grant("client-a", ["bridge.inspect"])
            core = FakeCore()
            agent = DevicePollingAgent(
                device_id=device_id, core=core, keystore=FakeKeyStore(),
                grants=grants, replay_ledger=ledger,
                transport=StoreTransport(store), clock=lambda: 1000,
            )
            try:
                result = agent.poll_once()
                self.assertEqual(result.status, "completed")
                self.assertEqual(store.get_request(envelope["request_id"])["status"], "completed")
                self.assertEqual(len(core.calls), 1)
            finally:
                grants.close()
                ledger.close()
                store.close()

    def test_https_transport_rejects_plain_http_and_redirects(self):
        with self.assertRaisesRegex(ValueError, "must_be_https"):
            HttpsRelayTransport("http://example.invalid")
        with self.assertRaisesRegex(ValueError, "must_be_https"):
            HttpsRelayTransport("https://user:pass@example.invalid")


    def test_remote_terminal_sessions_are_owned_by_the_creating_client(self):
        class SessionCore:
            def __init__(self):
                self.sessions = {}
                self.calls = []

            def list_tools(self):
                names = [
                    "bridge.terminal.session.start",
                    "bridge.terminal.session.write",
                    "bridge.terminal.session.read",
                    "bridge.terminal.session.close",
                    "bridge.terminal.session.list",
                ]
                return [{"name": name} for name in names]

            def call_tool(self, name, arguments):
                self.calls.append((name, arguments))
                if name == "bridge.terminal.session.start":
                    sid = "opaque-session-a"
                    self.sessions[sid] = {"session_id": sid, "status": "running"}
                    return {"ok": True, "data": {"session_id": sid}}
                if name == "bridge.terminal.session.list":
                    return {"ok": True, "data": {"sessions": list(self.sessions.values())}}
                if name == "bridge.terminal.session.close":
                    sid = arguments["session_id"]
                    self.sessions.pop(sid, None)
                    return {"ok": True, "data": {"session_id": sid}}
                return {"ok": True, "data": {"session_id": arguments["session_id"]}}

        scopes = [
            "bridge.terminal.session.start",
            "bridge.terminal.session.write",
            "bridge.terminal.session.read",
            "bridge.terminal.session.close",
            "bridge.terminal.session.list",
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            grants = DurableClientGrantStore(root / "state.sqlite3", clock=lambda: 1000)
            ledger = DurableReplayLedger(root / "state.sqlite3", clock=lambda: 1000)
            grants.grant("client-a", scopes)
            grants.grant("client-b", scopes)
            core = SessionCore()
            agent = DevicePollingAgent(
                device_id="device-a", core=core, keystore=FakeKeyStore(),
                grants=grants, replay_ledger=ledger,
                transport=FakeTransport(None), clock=lambda: 1000,
            )

            def dispatch(client_id, tool, arguments):
                request = create_request(
                    device_id="device-a", client_id=client_id, scope=tool,
                    tool=tool, arguments=arguments, ttl_seconds=60,
                    clock=lambda: 1000,
                )
                transport = FakeTransport(request.to_dict())
                agent.transport = transport
                result = agent.poll_once()
                return result, transport

            try:
                started, start_transport = dispatch(
                    "client-a", "bridge.terminal.session.start", {}
                )
                self.assertEqual(started.status, "completed")
                session_id = start_transport.responses[0][1]["result"]["data"]["session_id"]

                denied, denied_transport = dispatch(
                    "client-b", "bridge.terminal.session.write",
                    {"session_id": session_id, "data": "id\\n"},
                )
                self.assertEqual(denied.status, "rejected")
                self.assertEqual(
                    denied_transport.responses[0][1]["result"]["error"]["code"],
                    "session_not_owned",
                )

                hidden, hidden_transport = dispatch(
                    "client-b", "bridge.terminal.session.list", {}
                )
                self.assertEqual(hidden.status, "completed")
                self.assertEqual(
                    hidden_transport.responses[0][1]["result"]["data"]["sessions"], []
                )

                allowed, _ = dispatch(
                    "client-a", "bridge.terminal.session.write",
                    {"session_id": session_id, "data": "pwd\\n"},
                )
                self.assertEqual(allowed.status, "completed")
                self.assertEqual(len(core.calls), 3)
            finally:
                grants.close()
                ledger.close()

    def test_remote_terminal_session_close_removes_client_ownership(self):
        class SessionCore:
            def list_tools(self):
                return [{"name": name} for name in [
                    "bridge.terminal.session.start",
                    "bridge.terminal.session.close",
                ]]

            def call_tool(self, name, arguments):
                if name == "bridge.terminal.session.start":
                    return {"ok": True, "data": {"session_id": "session-close-a"}}
                return {"ok": True, "data": {"session_id": arguments["session_id"]}}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            grants = DurableClientGrantStore(root / "state.sqlite3", clock=lambda: 1000)
            ledger = DurableReplayLedger(root / "state.sqlite3", clock=lambda: 1000)
            scopes = ["bridge.terminal.session.start", "bridge.terminal.session.close"]
            grants.grant("client-a", scopes)
            grants.grant("client-b", scopes)
            agent = DevicePollingAgent(
                device_id="device-a", core=SessionCore(), keystore=FakeKeyStore(),
                grants=grants, replay_ledger=ledger,
                transport=FakeTransport(None), clock=lambda: 1000,
            )

            def dispatch(client_id, tool, arguments):
                request = create_request(
                    device_id="device-a", client_id=client_id, scope=tool,
                    tool=tool, arguments=arguments, ttl_seconds=60,
                    clock=lambda: 1000,
                )
                transport = FakeTransport(request.to_dict())
                agent.transport = transport
                result = agent.poll_once()
                return result, transport

            try:
                started, _ = dispatch("client-a", "bridge.terminal.session.start", {})
                self.assertEqual(started.status, "completed")
                closed, _ = dispatch(
                    "client-a", "bridge.terminal.session.close",
                    {"session_id": "session-close-a"},
                )
                self.assertEqual(closed.status, "completed")
                foreign, transport = dispatch(
                    "client-b", "bridge.terminal.session.close",
                    {"session_id": "session-close-a"},
                )
                self.assertEqual(foreign.status, "rejected")
                self.assertEqual(
                    transport.responses[0][1]["result"]["error"]["code"],
                    "session_not_owned",
                )
            finally:
                grants.close()
                ledger.close()



    def test_exited_remote_session_releases_ownership(self):
        class SessionCore:
            def __init__(self):
                self.sessions = {}

            def call_tool(self, name, arguments):
                if name == "bridge.terminal.session.start":
                    self.sessions["session-exit-a"] = {
                        "session_id": "session-exit-a", "status": "running"
                    }
                    return {"ok": True, "data": {"session_id": "session-exit-a"}}
                if name == "bridge.terminal.session.read":
                    self.sessions.pop(arguments["session_id"], None)
                    return {
                        "ok": True,
                        "data": {"session_id": arguments["session_id"], "status": "exited"},
                    }
                if name == "bridge.terminal.session.list":
                    return {"ok": True, "data": {"sessions": list(self.sessions.values())}}
                return {"ok": True, "data": {"session_id": arguments.get("session_id")}}

        core = SessionCore()
        agent = DevicePollingAgent(
            device_id="device-a", core=core, keystore=FakeKeyStore(),
            grants=None, replay_ledger=None, transport=FakeTransport(None),
            clock=lambda: 1000,
        )
        started = agent._dispatch_tool("client-a", "bridge.terminal.session.start", {})
        self.assertTrue(started["ok"])
        self.assertEqual(agent._session_owners, {"session-exit-a": "client-a"})

        read = agent._dispatch_tool(
            "client-a", "bridge.terminal.session.read",
            {"session_id": "session-exit-a"},
        )
        self.assertEqual(read["data"]["status"], "exited")
        self.assertEqual(agent._session_owners, {})

        foreign = agent._dispatch_tool(
            "client-b", "bridge.terminal.session.write",
            {"session_id": "session-exit-a", "data": "whoami\\n"},
        )
        self.assertEqual(foreign["error"]["code"], "session_not_owned")

    def test_session_list_prunes_ownership_for_naturally_removed_sessions(self):
        class SessionCore:
            def call_tool(self, name, arguments):
                return {"ok": True, "data": {"sessions": []}}

        agent = DevicePollingAgent(
            device_id="device-a", core=SessionCore(), keystore=FakeKeyStore(),
            grants=None, replay_ledger=None, transport=FakeTransport(None),
            clock=lambda: 1000,
        )
        agent._session_owners["already-exited"] = "client-a"
        listed = agent._dispatch_tool("client-a", "bridge.terminal.session.list", {})
        self.assertEqual(listed["data"]["sessions"], [])
        self.assertEqual(agent._session_owners, {})


if __name__ == "__main__":
    unittest.main()
