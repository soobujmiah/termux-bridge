import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from termux_bridge.approvals import (
    ApprovalAlreadyConsumed,
    ApprovalDenied,
    ApprovalExpired,
    ApprovalInvalid,
    ApprovalStore,
    OwnerApprovalAuthority,
)


class OwnerApprovalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = [1000.0]
        self.store = ApprovalStore(
            Path(self.temp.name) / "private" / "approvals.sqlite3",
            clock=lambda: self.now[0],
        )
        self.plan = {
            "schema_version": "1.0.0",
            "environment": "native",
            "packages": ["git", "python"],
            "source": "https://packages.example/repo",
            "versions": {"git": "2.50.0", "python": "3.13.0"},
            "dependencies": ["libffi"],
            "storage_estimate_bytes": 123456,
            "side_effects": ["download", "install", "run package scripts"],
            "approval_eligible": True,
        }
        canonical = json.dumps(self.plan, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        self.plan["plan_digest"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def tearDown(self):
        self.temp.cleanup()

    def authority(self, confirm=lambda prompt: True):
        return OwnerApprovalAuthority(
            self.store, owner_id="owner-a", device_id="device-a",
            confirm_locally=confirm,
        )

    def test_owner_must_confirm_through_local_callback(self):
        authority = self.authority(lambda prompt: False)
        with self.assertRaises(ApprovalDenied):
            authority.issue(environment="native", operation="package_install", plan=self.plan)
        with self.assertRaises(ApprovalInvalid):
            self.store.get("missing", owner_id="owner-a")

    def test_plan_not_eligible_cannot_be_approved(self):
        plan = dict(self.plan, approval_eligible=False)
        with self.assertRaises(ApprovalInvalid):
            self.authority().issue(environment="native", operation="package_install", plan=plan)

    def test_confirmation_receives_exact_plan_and_local_identity(self):
        seen = {}
        def confirm(prompt):
            seen.update(prompt)
            return True
        record = self.authority(confirm).issue(
            environment="native", operation="package_install", plan=self.plan
        )
        self.assertEqual(seen["owner_id"], "owner-a")
        self.assertEqual(seen["device_id"], "device-a")
        self.assertEqual(seen["plan"], self.plan)
        self.assertEqual(record.plan_digest, self.plan["plan_digest"])

    def test_approval_is_bound_to_owner_device_environment_operation_and_digest(self):
        record = self.authority().issue(
            environment="native", operation="package_install", plan=self.plan
        )
        for kwargs in (
            {"owner_id": "owner-b", "device_id": "device-a", "environment": "native",
             "operation": "package_install", "plan_digest": self.plan["plan_digest"]},
            {"owner_id": "owner-a", "device_id": "device-b", "environment": "native",
             "operation": "package_install", "plan_digest": self.plan["plan_digest"]},
            {"owner_id": "owner-a", "device_id": "device-a", "environment": "debian",
             "operation": "package_install", "plan_digest": "a" * 64},
            {"owner_id": "owner-a", "device_id": "device-a", "environment": "native",
             "operation": "service_restart", "plan_digest": "a" * 64},
            {"owner_id": "owner-a", "device_id": "device-a", "environment": "native",
             "operation": "package_install", "plan_digest": "b" * 64},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ApprovalInvalid):
                self.store.consume(record.approval_id, **kwargs)

    def test_approval_can_be_consumed_only_once(self):
        record = self.authority().issue(
            environment="native", operation="package_install", plan=self.plan
        )
        args = dict(owner_id="owner-a", device_id="device-a", environment="native",
                    operation="package_install", plan_digest=self.plan["plan_digest"])
        consumed = self.store.consume(record.approval_id, **args)
        self.assertEqual(consumed.approval_id, record.approval_id)
        with self.assertRaises(ApprovalAlreadyConsumed):
            self.store.consume(record.approval_id, **args)

    def test_expired_approval_is_rejected(self):
        record = self.authority().issue(
            environment="native", operation="package_install", plan=self.plan,
            ttl_seconds=30,
        )
        self.now[0] += 30
        with self.assertRaises(ApprovalExpired):
            self.store.consume(
                record.approval_id, owner_id="owner-a", device_id="device-a",
                environment="native", operation="package_install",
                plan_digest=self.plan["plan_digest"],
            )

    def test_approval_record_is_immutable(self):
        record = self.authority().issue(
            environment="native", operation="package_install", plan=self.plan
        )
        with self.store._connect() as db:
            with self.assertRaisesRegex(Exception, "approval_records_are_immutable"):
                db.execute("UPDATE approvals SET operation='reboot' WHERE approval_id=?",
                           (record.approval_id,))
            with self.assertRaisesRegex(Exception, "approval_records_are_immutable"):
                db.execute("DELETE FROM approvals WHERE approval_id=?", (record.approval_id,))

    def test_approval_survives_store_reopen(self):
        record = self.authority().issue(
            environment="native", operation="package_install", plan=self.plan
        )
        reopened = ApprovalStore(
            Path(self.temp.name) / "private" / "approvals.sqlite3",
            clock=lambda: self.now[0],
        )
        self.assertEqual(
            reopened.get(record.approval_id, owner_id="owner-a").plan_digest,
            self.plan["plan_digest"],
        )

    def test_invalid_ttl_and_digest_are_rejected(self):
        with self.assertRaises(ValueError):
            self.authority().issue(
                environment="native", operation="package_install",
                plan=self.plan, ttl_seconds=0,
            )
        invalid = dict(self.plan, plan_digest="b" * 64)
        with self.assertRaisesRegex(ApprovalInvalid, "plan_digest_payload_mismatch"):
            self.authority().issue(
                environment="native", operation="package_install", plan=invalid,
            )


if __name__ == "__main__":
    unittest.main()
