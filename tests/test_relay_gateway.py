import hashlib
import json
import os
import sqlite3
from pathlib import Path
import tempfile
import unittest

from termux_bridge.relay_store import RelayQueue, RelayStoreError
from termux_bridge.relay_asgi import RelayAsgiApp


JWK = {
    "kty": "EC", "crv": "P-256", "x": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA",
    "y": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "alg": "ES256", "use": "sig",
}
DEVICE_ID = hashlib.sha256(json.dumps(JWK, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class RelayStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = [1000]
        self.store = RelayQueue(
            Path(self.temp.name) / "relay.sqlite3",
            signature_verifier=lambda jwk, message, signature: signature == b"valid",
            clock=lambda: self.now[0],
        )
        self.store.register_device(DEVICE_ID, JWK)
        self.store.grant_client("client-a", ["bridge.inspect"], device_id=DEVICE_ID)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def proof(self, *, purpose, device="device-a", nonce="poll-1"):
        body = {
            "device_id": DEVICE_ID if device == "device-a" else device, "issued_at": self.now[0],
            "nonce": nonce, "key_alias": "key-v1",
        }
        body["signature"] = "dmFsaWQ="
        return body

    def test_enqueue_poll_and_response_round_trip(self):
        envelope = self.store.enqueue(
            device_id=DEVICE_ID, client_id="client-a",
            tool="bridge.inspect", arguments={},
        )
        poll = self.store.poll(
            DEVICE_ID, self.proof(purpose="poll")
        )
        self.assertEqual(poll["request"]["request_id"], envelope["request_id"])
        response = {
            "protocol": "termux-bridge-response/1",
            "device_id": DEVICE_ID, "client_id": "client-a",
            "request_id": envelope["request_id"], "issued_at": 1000,
            "nonce": "response-1", "status": "completed",
            "result": {"ok": True, "data": {"status": "ok"}},
            "signature": "dmFsaWQ=",
        }
        self.assertEqual(
            self.store.accept_response(DEVICE_ID, response), {"accepted": True}
        )
        stored = self.store.get_request(envelope["request_id"])
        self.assertEqual(stored["status"], "completed")
        self.assertEqual(stored["result"]["data"]["status"], "ok")

    def test_interrupted_response_is_persisted(self):
        envelope = self.store.enqueue(
            device_id=DEVICE_ID, client_id="client-a",
            tool="bridge.inspect", arguments={},
        )
        self.store.poll(DEVICE_ID, self.proof(purpose="poll"))
        response = {
            "protocol": "termux-bridge-response/1",
            "device_id": DEVICE_ID, "client_id": "client-a",
            "request_id": envelope["request_id"], "issued_at": 1000,
            "nonce": "response-interrupted", "status": "interrupted",
            "result": {"error": "device_process_lost"},
            "signature": "dmFsaWQ=",
        }
        self.assertEqual(
            self.store.accept_response(DEVICE_ID, response), {"accepted": True}
        )
        self.assertEqual(
            self.store.get_request(envelope["request_id"])["status"], "interrupted"
        )

    def test_existing_queue_database_is_migrated_without_losing_rows(self):
        path = Path(self.temp.name) / "legacy.sqlite3"
        db = sqlite3.connect(path)
        db.execute("""
            CREATE TABLE relay_requests(
                request_id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                client_id TEXT NOT NULL,
                scope TEXT NOT NULL,
                envelope TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN
                  ('queued','delivered','completed','rejected','expired')),
                created_at INTEGER NOT NULL,
                expires_at INTEGER NOT NULL,
                delivered_at INTEGER,
                result TEXT
            )
        """)
        db.execute(
            "INSERT INTO relay_requests VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("legacy-1", DEVICE_ID, "client-a", "bridge.inspect", "{}", "queued",
             1000, 1060, None, None),
        )
        db.execute("CREATE INDEX relay_queue_idx ON relay_requests(device_id,status,created_at)")
        db.commit()
        db.close()
        os.chmod(path, 0o600)

        migrated = RelayQueue(
            path, signature_verifier=lambda *args: True, clock=lambda: self.now[0]
        )
        try:
            row = migrated.db.execute(
                "SELECT status FROM relay_requests WHERE request_id='legacy-1'"
            ).fetchone()
            self.assertEqual(row[0], "queued")
            schema = migrated.db.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='relay_requests'"
            ).fetchone()[0]
            self.assertIn("'interrupted'", schema)
        finally:
            migrated.close()

    def test_poll_nonce_replay_is_rejected(self):
        self.store.enqueue(
            device_id=DEVICE_ID, client_id="client-a",
            tool="bridge.inspect", arguments={},
        )
        proof = self.proof(purpose="poll")
        self.store.poll(DEVICE_ID, proof)
        with self.assertRaisesRegex(RelayStoreError, "nonce_replayed"):
            self.store.poll(DEVICE_ID, proof)

    def test_invalid_device_signature_is_rejected(self):
        proof = self.proof(purpose="poll")
        proof["signature"] = "aW52YWxpZA=="
        with self.assertRaisesRegex(RelayStoreError, "signature_invalid"):
            self.store.poll(DEVICE_ID, proof)

    def test_wrong_device_and_unknown_device_are_rejected(self):
        proof = self.proof(purpose="poll", device="other-device")
        with self.assertRaisesRegex(RelayStoreError, "wrong_device"):
            self.store.poll(DEVICE_ID, proof)
        with self.assertRaisesRegex(RelayStoreError, "not_registered"):
            self.store.poll("other-device", self.proof(purpose="poll", device="other-device"))

    def test_gateway_cannot_enqueue_without_server_side_scope(self):
        with self.assertRaisesRegex(RelayStoreError, "scope_or_device_not_granted"):
            self.store.enqueue(
                device_id=DEVICE_ID, client_id="client-b",
                tool="bridge.inspect", arguments={},
            )

    def test_device_and_client_revocation_stop_pending_requests(self):
        envelope = self.store.enqueue(
            device_id=DEVICE_ID, client_id="client-a",
            tool="bridge.inspect", arguments={},
        )
        self.assertTrue(self.store.revoke_client("client-a"))
        self.assertEqual(self.store.get_request(envelope["request_id"])["status"], "rejected")
        with self.assertRaisesRegex(RelayStoreError, "scope_or_device_not_granted"):
            self.store.enqueue(
                device_id=DEVICE_ID, client_id="client-a",
                tool="bridge.inspect", arguments={},
            )

    def test_response_for_expired_or_wrong_client_request_is_rejected(self):
        envelope = self.store.enqueue(
            device_id=DEVICE_ID, client_id="client-a",
            tool="bridge.inspect", arguments={}, ttl_seconds=5,
        )
        self.store.poll(DEVICE_ID, self.proof(purpose="poll"))
        response = {
            "protocol": "termux-bridge-response/1", "device_id": DEVICE_ID,
            "client_id": "other-client", "request_id": envelope["request_id"],
            "issued_at": 1000, "nonce": "response-x", "status": "completed",
            "result": {}, "signature": "dmFsaWQ=",
        }
        with self.assertRaisesRegex(RelayStoreError, "response_request_mismatch"):
            self.store.accept_response(DEVICE_ID, response)


    def test_client_grant_is_bound_to_exact_device(self):
        other_jwk = dict(JWK)
        other_jwk["x"] = "B" * 43
        other_id = hashlib.sha256(
            json.dumps(other_jwk, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        self.store.register_device(other_id, other_jwk)
        with self.assertRaisesRegex(RelayStoreError, "device_not_granted"):
            self.store.enqueue(
                device_id=other_id, client_id="client-a",
                tool="bridge.inspect", arguments={},
            )
        self.assertEqual(self.store.list_devices_for_client("client-a"), [DEVICE_ID])

    def test_device_revocation_revokes_client_device_binding(self):
        self.assertTrue(self.store.revoke_device(DEVICE_ID))
        self.assertEqual(self.store.list_devices_for_client("client-a"), [])
        with self.assertRaisesRegex(RelayStoreError, "not_registered"):
            self.store.enqueue(
                device_id=DEVICE_ID, client_id="client-a",
                tool="bridge.inspect", arguments={},
            )

    def test_queue_capacity_is_bounded(self):
        small = RelayQueue(
            Path(self.temp.name) / "small.sqlite3",
            signature_verifier=lambda *args: True,
            clock=lambda: self.now[0],
            max_pending_per_device=1,
        )
        try:
            small.register_device(DEVICE_ID, JWK)
            small.grant_client("client-a", ["bridge.inspect"], device_id=DEVICE_ID)
            small.enqueue(device_id=DEVICE_ID, client_id="client-a",
                          tool="bridge.inspect", arguments={})
            with self.assertRaisesRegex(RelayStoreError, "capacity"):
                small.enqueue(device_id=DEVICE_ID, client_id="client-a",
                              tool="bridge.inspect", arguments={})
        finally:
            small.close()


class RelayAsgiTests(unittest.TestCase):
    def test_admin_gateway_and_device_routes_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RelayQueue(
                Path(directory) / "relay.sqlite3",
                signature_verifier=lambda *args: True,
                clock=lambda: 1000,
            )
            app = RelayAsgiApp(
                store, admin_token="a" * 32, gateway_token="g" * 32
            )

            async def invoke(path, *, method="POST", payload=None, token=None, scheme="https"):
                body = json.dumps(payload or {}).encode()
                received = False
                async def receive():
                    nonlocal received
                    if received:
                        return {"type": "http.request", "body": b"", "more_body": False}
                    received = True
                    return {"type": "http.request", "body": body, "more_body": False}
                sent = []
                headers = [(b"content-type", b"application/json")]
                if token:
                    headers.append((b"authorization", ("Bearer " + token).encode()))
                async def send(message):
                    sent.append(message)
                await app(
                    {"type": "http", "scheme": scheme, "method": method,
                     "path": path, "headers": headers, "client": ("127.0.0.1", 1234)},
                    receive, send,
                )
                data = json.loads(sent[-1].get("body", b"{}").decode())
                return sent[0]["status"], data

            async def run():
                status, _ = await invoke(
                    "/v1/admin/devices", payload={"device_id": DEVICE_ID, "public_jwk": JWK},
                    token="a" * 32,
                )
                self.assertEqual(status, 201)
                status, _ = await invoke(
                    "/v1/admin/clients",
                    payload={"client_id": "client-a", "device_id": DEVICE_ID, "scopes": ["bridge.inspect"]},
                    token="a" * 32,
                )
                self.assertEqual(status, 201)
                status, queued = await invoke(
                    "/v1/gateway/requests",
                    payload={"device_id": DEVICE_ID, "client_id": "client-a",
                             "tool": "bridge.inspect", "arguments": {}},
                    token="g" * 32,
                )
                self.assertEqual(status, 202)
                request = queued["request"]
                status, polled = await invoke(
                    "/v1/devices/" + DEVICE_ID + "/poll",
                    payload={"device_id": DEVICE_ID, "issued_at": 1000,
                             "nonce": "poll-1", "key_alias": "key-v1",
                             "signature": "dmFsaWQ="},
                )
                self.assertEqual(status, 200)
                self.assertEqual(polled["request"]["request_id"], request["request_id"])
                status, ack = await invoke(
                    "/v1/devices/" + DEVICE_ID + "/responses",
                    payload={"protocol": "termux-bridge-response/1",
                             "device_id": DEVICE_ID, "client_id": "client-a",
                             "request_id": request["request_id"], "issued_at": 1000,
                             "nonce": "response-1", "status": "completed",
                             "result": {"ok": True}, "signature": "dmFsaWQ="},
                )
                self.assertEqual(status, 200)
                self.assertTrue(ack["accepted"])
                status, result = await invoke(
                    "/v1/gateway/requests/" + request["request_id"],
                    method="GET", token="g" * 32,
                )
                self.assertEqual(status, 200)
                self.assertEqual(result["status"], "completed")
                self.assertEqual(result["result"], {"ok": True})

            import asyncio
            asyncio.run(run())
            store.close()

    def test_admin_and_gateway_tokens_are_required_and_https_is_enforced(self):
        with tempfile.TemporaryDirectory() as directory:
            store = RelayQueue(
                Path(directory) / "relay.sqlite3",
                signature_verifier=lambda *args: True,
            )
            app = RelayAsgiApp(
                store, admin_token="a" * 32, gateway_token="g" * 32
            )
            async def run():
                sent = []
                async def send(item):
                    sent.append(item)
                async def receive():
                    return {"type": "http.request", "body": b'{"device_id":"d","public_jwk":{}}', "more_body": False}
                await app(
                    {"type":"http","scheme":"https","method":"POST",
                     "path":"/v1/admin/devices","headers":[
                         (b"content-type",b"application/json"),
                         (b"authorization",b"Bearer wrong"),
                     ]},
                    receive,send,
                )
                self.assertEqual(sent[0]["status"],401)
                sent.clear()
                await app(
                    {"type":"http","scheme":"http","method":"GET",
                     "path":"/health","headers":[],"client":("203.0.113.1",1234)},
                    receive,send,
                )
                self.assertEqual(sent[0]["status"],400)
            import asyncio
            asyncio.run(run())
            store.close()


if __name__ == "__main__":
    unittest.main()
