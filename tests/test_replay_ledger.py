import os
from pathlib import Path
import tempfile
import unittest

from termux_bridge.replay_ledger import (
    DurableReplayLedger,
    ReplayLedgerFull,
    ReplayLedgerError,
)


class DurableReplayLedgerTests(unittest.TestCase):
    def make_request(self, request_id="req-1", *, now=1000, client="client-a", device="device-a"):
        return (request_id, client, device, now, now + 60, "a" * 64)

    def test_claim_is_durable_and_duplicate_is_rejected_after_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state" / "replay.sqlite3"
            ledger = DurableReplayLedger(path, clock=lambda: 1000)
            self.assertTrue(ledger.claim(*self.make_request()))
            ledger.close()

            reopened = DurableReplayLedger(path, clock=lambda: 1000)
            try:
                self.assertFalse(reopened.claim(*self.make_request()))
                record = reopened.get("req-1")
                self.assertEqual(record.status, "accepted")
                self.assertEqual(record.client_id, "client-a")
            finally:
                reopened.close()

    def test_duplicate_request_id_cannot_be_reused_by_another_client_or_device(self):
        with tempfile.TemporaryDirectory() as directory:
            with DurableReplayLedger(Path(directory) / "ledger.db", clock=lambda: 1000) as ledger:
                self.assertTrue(ledger.claim(*self.make_request()))
                self.assertFalse(ledger.claim(*self.make_request(client="client-b", device="device-b")))

    def test_request_state_transitions_are_one_way(self):
        with tempfile.TemporaryDirectory() as directory:
            with DurableReplayLedger(Path(directory) / "ledger.db", clock=lambda: 1000) as ledger:
                self.assertTrue(ledger.claim(*self.make_request()))
                self.assertTrue(ledger.complete("req-1", "b" * 64))
                self.assertFalse(ledger.complete("req-1", "c" * 64))
                record = ledger.get("req-1")
                self.assertEqual(record.status, "completed")
                self.assertEqual(record.response_sha256, "b" * 64)

    def test_interrupted_request_remains_consumed(self):
        with tempfile.TemporaryDirectory() as directory:
            with DurableReplayLedger(Path(directory) / "ledger.db", clock=lambda: 1000) as ledger:
                self.assertTrue(ledger.claim(*self.make_request()))
                self.assertTrue(ledger.mark_interrupted("req-1"))
                self.assertFalse(ledger.claim(*self.make_request()))

    def test_capacity_fails_closed_when_only_accepted_records_remain(self):
        with tempfile.TemporaryDirectory() as directory:
            with DurableReplayLedger(
                Path(directory) / "ledger.db", max_records=1, clock=lambda: 1000
            ) as ledger:
                self.assertTrue(ledger.claim(*self.make_request()))
                with self.assertRaises(ReplayLedgerFull):
                    ledger.claim(*self.make_request("req-2"))

    def test_expired_accepted_claim_is_pruned_after_retention(self):
        now = [1000]
        with tempfile.TemporaryDirectory() as directory:
            with DurableReplayLedger(
                Path(directory) / "ledger.db", max_records=1,
                retention_seconds=30, clock=lambda: now[0],
            ) as ledger:
                self.assertTrue(ledger.claim(*self.make_request()))
                now[0] = 1200
                request = ("req-2", "client-a", "device-a", 1200, 1260, "c" * 64)
                self.assertTrue(ledger.claim(*request))
                self.assertEqual(ledger.count(), 1)

    def test_terminal_records_are_pruned_only_after_retention(self):
        now = [1000]
        with tempfile.TemporaryDirectory() as directory:
            with DurableReplayLedger(
                Path(directory) / "ledger.db", max_records=1,
                retention_seconds=30, clock=lambda: now[0],
            ) as ledger:
                self.assertTrue(ledger.claim(*self.make_request()))
                self.assertTrue(ledger.complete("req-1", "b" * 64))
                now[0] = 1200
                request = ("req-2", "client-a", "device-a", 1200, 1260, "c" * 64)
                self.assertTrue(ledger.claim(*request))
                self.assertEqual(ledger.count(), 1)

    def test_invalid_time_digest_and_identifiers_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with DurableReplayLedger(Path(directory) / "ledger.db", clock=lambda: 1000) as ledger:
                for request in (
                    ("bad space", "client-a", "device-a", 1000, 1060, "a" * 64),
                    ("req-2", "client-a", "device-a", 1000, 1201, "a" * 64),
                    ("req-3", "client-a", "device-a", 1000, 1060, "not-a-digest"),
                ):
                    with self.assertRaises(ValueError):
                        ledger.claim(*request)

    def test_ledger_and_directory_permissions_are_private(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private" / "replay.sqlite3"
            with DurableReplayLedger(path, clock=lambda: 1000):
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)

    def test_symlink_database_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "target.db"
            target.write_bytes(b"")
            link = root / "link.db"
            link.symlink_to(target)
            with self.assertRaises(PermissionError):
                DurableReplayLedger(link)

    def test_symlink_parent_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir()
            link = root / "link"
            link.symlink_to(real, target_is_directory=True)
            with self.assertRaises(PermissionError):
                DurableReplayLedger(link / "replay.sqlite3")

    def test_symlink_in_ancestor_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir()
            link = root / "link"
            link.symlink_to(real, target_is_directory=True)
            with self.assertRaises(PermissionError):
                DurableReplayLedger(link / "nested" / "replay.sqlite3")



if __name__ == "__main__":
    unittest.main()
