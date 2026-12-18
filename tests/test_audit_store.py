import sqlite3
import tempfile
import unittest
from pathlib import Path

from termux_bridge.audit import AuditEvent
from termux_bridge.audit_store import AuditIntegrityError, AuditStore


class AuditStoreTests(unittest.TestCase):
    def make_event(self, request_id):
        return AuditEvent(
            request_id=request_id,
            client_id="bridge-local",
            tool="ternux.guest.execute",
            environment="ternux-guest",
            policy_decision="allow",
            exit_status="authorized",
            duration_ms=0,
            metadata={"guest": "debian", "api_key": "must-not-persist"},
        )

    def test_append_and_verify_hash_chain(self):
        with tempfile.TemporaryDirectory() as directory:
            store = AuditStore(Path(directory) / "audit.sqlite3")
            first = store.append(self.make_event("req-1"))
            second = store.append(self.make_event("req-2"))
            self.assertNotEqual(first, second)
            self.assertTrue(store.verify())
            events = store.events()
            self.assertEqual(len(events), 2)
            self.assertEqual(events[0]["event"]["metadata"]["api_key"], "[REDACTED]")
            self.assertEqual(events[1]["previous_hash"], first)

    def test_audit_rows_are_append_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.sqlite3"
            store = AuditStore(path)
            store.append(self.make_event("req-1"))
            with sqlite3.connect(path) as db:
                with self.assertRaisesRegex(sqlite3.DatabaseError, "append_only"):
                    db.execute("UPDATE audit_events SET event_json='{}' WHERE sequence=1")
                with self.assertRaisesRegex(sqlite3.DatabaseError, "append_only"):
                    db.execute("DELETE FROM audit_events WHERE sequence=1")

    def test_verification_detects_tampered_event(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.sqlite3"
            store = AuditStore(path)
            store.append(self.make_event("req-1"))
            with sqlite3.connect(path) as db:
                db.execute("DROP TRIGGER audit_events_no_update")
                db.execute("UPDATE audit_events SET event_json='{}' WHERE sequence=1")
            with self.assertRaises(AuditIntegrityError):
                store.verify()

    def test_verification_detects_removed_or_reordered_link(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.sqlite3"
            store = AuditStore(path)
            store.append(self.make_event("req-1"))
            store.append(self.make_event("req-2"))
            with sqlite3.connect(path) as db:
                db.execute("DROP TRIGGER audit_events_no_delete")
                db.execute("DELETE FROM audit_events WHERE sequence=1")
            with self.assertRaises(AuditIntegrityError):
                store.verify()


if __name__ == "__main__":
    unittest.main()
