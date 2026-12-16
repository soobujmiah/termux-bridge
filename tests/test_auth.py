import unittest
from concurrent.futures import ThreadPoolExecutor

from termux_bridge.auth import (
    AuthenticationError,
    InMemoryCredentialStore,
    ReplayGuard,
)


class FakeClock:
    def __init__(self, now=1000):
        self.now = now

    def __call__(self):
        return self.now


class AuthenticationPrimitiveTests(unittest.TestCase):
    def test_issue_and_verify_scoped_credential(self):
        clock = FakeClock()
        store = InMemoryCredentialStore(clock=clock, token_factory=lambda: "x" * 48)
        credential = store.issue("client-a", ("inspect", "policy.preview"), ttl_seconds=60)
        verified = store.verify("client-a", credential.token, "inspect")
        self.assertEqual(verified.client_id, "client-a")
        self.assertIn("policy.preview", verified.scopes)

    def test_wrong_token_is_rejected(self):
        store = InMemoryCredentialStore(token_factory=lambda: "x" * 48)
        store.issue("client-a", ("inspect",))
        with self.assertRaises(AuthenticationError):
            store.verify("client-a", "y" * 48)

    def test_scope_is_not_escalated(self):
        store = InMemoryCredentialStore(token_factory=lambda: "x" * 48)
        credential = store.issue("client-a", ("inspect",))
        with self.assertRaises(AuthenticationError):
            store.verify("client-a", credential.token, "filesystem.write")

    def test_expiry_and_revocation(self):
        clock = FakeClock()
        store = InMemoryCredentialStore(clock=clock, token_factory=lambda: "x" * 48)
        credential = store.issue("client-a", ("inspect",), ttl_seconds=2)
        clock.now += 2
        with self.assertRaises(AuthenticationError):
            store.verify("client-a", credential.token)
        credential = store.issue("client-b", ("inspect",))
        self.assertTrue(store.revoke("client-b"))
        with self.assertRaises(AuthenticationError):
            store.verify("client-b", credential.token)

    def test_nonce_is_single_use_per_client(self):
        guard = ReplayGuard()
        self.assertTrue(guard.accept("client-a", "nonce-1"))
        with self.assertRaises(AuthenticationError):
            guard.accept("client-a", "nonce-1")
        self.assertTrue(guard.accept("client-b", "nonce-1"))

    def test_concurrent_replay_is_rejected(self):
        guard = ReplayGuard()
        def attempt(_):
            try:
                return guard.accept("client-a", "same-nonce")
            except AuthenticationError:
                return False
        with ThreadPoolExecutor(max_workers=12) as pool:
            outcomes = list(pool.map(attempt, range(24)))
        self.assertEqual(sum(outcomes), 1)

    def test_nonce_expiry_and_capacity(self):
        clock = FakeClock()
        guard = ReplayGuard(clock=clock, max_entries=1, ttl_seconds=3)
        guard.accept("client-a", "nonce-1")
        with self.assertRaises(AuthenticationError):
            guard.accept("client-b", "nonce-2")
        clock.now += 3
        self.assertTrue(guard.accept("client-b", "nonce-2"))

    def test_invalid_lifetime_and_empty_scope_rejected(self):
        store = InMemoryCredentialStore(token_factory=lambda: "x" * 48)
        with self.assertRaises(ValueError):
            store.issue("client-a", (), ttl_seconds=10)
        with self.assertRaises(ValueError):
            store.issue("client-a", ("inspect",), ttl_seconds=86401)


    def test_owner_issued_pairing_code_is_single_use_and_scoped(self):
        clock = FakeClock()
        credentials = InMemoryCredentialStore(clock=clock, token_factory=lambda: "t" * 48)
        from termux_bridge.auth import PairingCodeStore
        pairings = PairingCodeStore(
            credentials, clock=clock, code_factory=lambda: "p" * 48
        )
        code = pairings.issue(("inspect",), ttl_seconds=60)
        credential = pairings.consume(code.code, "chatgpt-client")
        verified = credentials.verify("chatgpt-client", credential.token, "inspect")
        self.assertEqual(verified.scopes, ("inspect",))
        with self.assertRaises(AuthenticationError):
            pairings.consume(code.code, "second-client")

    def test_pairing_code_expiry_and_capacity(self):
        clock = FakeClock()
        credentials = InMemoryCredentialStore(clock=clock, token_factory=lambda: "t" * 48)
        from termux_bridge.auth import PairingCodeStore
        pairings = PairingCodeStore(
            credentials, clock=clock, code_factory=lambda: "p" * 48, max_pending=1
        )
        code = pairings.issue(("inspect",), ttl_seconds=30)
        with self.assertRaises(AuthenticationError):
            pairings.issue(("inspect",), ttl_seconds=30)
        clock.now += 30
        with self.assertRaises(AuthenticationError):
            pairings.consume(code.code, "client-a")
        self.assertEqual(pairings.issue(("inspect",), ttl_seconds=30).expires_at, 1060)

    def test_pairing_code_rejects_unsafe_lifetime(self):
        from termux_bridge.auth import PairingCodeStore
        pairings = PairingCodeStore(
            InMemoryCredentialStore(), code_factory=lambda: "p" * 48
        )
        with self.assertRaises(ValueError):
            pairings.issue(("inspect",), ttl_seconds=10)


if __name__ == "__main__":
    unittest.main()
