import tempfile
import unittest
from pathlib import Path

from termux_bridge.jobs import (
    InvalidJobTransition,
    JobNotFound,
    JobState,
    JobStore,
)


class JobStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "state" / "jobs.sqlite3"
        self.store = JobStore(self.db, max_log_bytes_per_job=12)

    def tearDown(self):
        self.temp.cleanup()

    def test_job_survives_store_recreation(self):
        job = self.store.create(owner_id="owner-a", environment="native", action="install")
        reopened = JobStore(self.db).get(job.job_id, owner_id="owner-a")
        self.assertEqual(reopened.state, JobState.QUEUED.value)
        self.assertEqual(reopened.environment, "native")

    def test_owner_scoping_hides_other_owners_jobs(self):
        job = self.store.create(owner_id="owner-a", environment="native", action="build")
        with self.assertRaises(JobNotFound):
            self.store.get(job.job_id, owner_id="owner-b")

    def test_approval_reference_is_immutable(self):
        job = self.store.create(
            owner_id="owner-a", environment="native", action="install",
            state=JobState.AWAITING_APPROVAL, approval_ref="plan:abc",
        )
        with self.assertRaises(InvalidJobTransition):
            self.store.transition(
                job.job_id, owner_id="owner-a", state=JobState.QUEUED,
                approval_ref="plan:changed",
            )

    def test_valid_lifecycle_and_result(self):
        job = self.store.create(owner_id="owner-a", environment="guest:debian", action="build")
        job = self.store.transition(job.job_id, owner_id="owner-a", state=JobState.RUNNING)
        job = self.store.transition(job.job_id, owner_id="owner-a", state=JobState.VERIFYING)
        job = self.store.transition(
            job.job_id, owner_id="owner-a", state=JobState.SUCCEEDED,
            exit_code=0, result={"artifact_count": 2},
        )
        self.assertEqual(job.state, "succeeded")
        self.assertEqual(job.to_dict()["result"], {"artifact_count": 2})

    def test_terminal_state_cannot_be_reopened(self):
        job = self.store.create(owner_id="owner-a", environment="native", action="test")
        self.store.transition(job.job_id, owner_id="owner-a", state=JobState.CANCELLED)
        with self.assertRaises(InvalidJobTransition):
            self.store.transition(job.job_id, owner_id="owner-a", state=JobState.RUNNING)

    def test_logs_are_bounded_and_owner_scoped(self):
        job = self.store.create(owner_id="owner-a", environment="native", action="render")
        self.assertEqual(self.store.append_log(
            job.job_id, owner_id="owner-a", stream="stdout", content="abcdefghijklmnop"
        ), 12)
        logs = self.store.logs(job.job_id, owner_id="owner-a")
        self.assertEqual("".join(x["content"] for x in logs), "abcdefghijkl")
        with self.assertRaises(JobNotFound):
            self.store.logs(job.job_id, owner_id="owner-b")


    def test_job_logs_redact_common_credentials_before_storage(self):
        store = JobStore(self.db.parent / "redaction.sqlite3", max_log_bytes_per_job=1024)
        job = store.create(owner_id="owner-a", environment="native", action="shell")
        secret_output = (
            "api_key=sk-live-123 Bearer eyJhbGciOi.test.signature "
            "https://user:password@example.test/path"
        )
        store.append_log(
            job.job_id, owner_id="owner-a", stream="stdout", content=secret_output
        )
        stored = "".join(item["content"] for item in store.logs(
            job.job_id, owner_id="owner-a"
        ))
        self.assertNotIn("sk-live-123", stored)
        self.assertNotIn("eyJhbGciOi.test.signature", stored)
        self.assertNotIn("user:password@", stored)
        self.assertGreaterEqual(stored.count("[REDACTED]"), 3)

    def test_reconcile_running_jobs_as_interrupted_without_claiming_process_stopped(self):
        store = JobStore(self.db.parent / "recovery.sqlite3")
        job = store.create(owner_id="owner-a", environment="native", action="shell")
        store.transition(job.job_id, owner_id="owner-a", state=JobState.RUNNING)
        recovered = store.reconcile_interrupted_jobs(owner_id="owner-a")
        self.assertEqual(recovered, [job.job_id])
        record = store.get(job.job_id, owner_id="owner-a")
        self.assertEqual(record.state, JobState.INTERRUPTED.value)
        self.assertEqual(record.error_code, "bridge_restarted_process_state_unknown")
        logs = store.logs(job.job_id, owner_id="owner-a")
        self.assertIn("may still be running", logs[-1]["content"])
        self.assertEqual(store.reconcile_interrupted_jobs(owner_id="owner-a"), [])

    def test_recovery_log_obeys_configured_log_byte_limit(self):
        store = JobStore(self.db.parent / "bounded.sqlite3", max_log_bytes_per_job=12)
        job = store.create(owner_id="owner-a", environment="native", action="shell")
        store.transition(job.job_id, owner_id="owner-a", state=JobState.RUNNING)
        store.reconcile_interrupted_jobs(owner_id="owner-a")
        logs = store.logs(job.job_id, owner_id="owner-a")
        self.assertLessEqual(sum(item["byte_length"] for item in logs), 12)
        self.assertEqual(sum(item["byte_length"] for item in logs), 12)

    def test_parent_job_must_belong_to_same_owner(self):
        parent = self.store.create(owner_id="owner-a", environment="native", action="parent")
        child = self.store.create(
            owner_id="owner-a", environment="guest:debian", action="dependency",
            parent_job_id=parent.job_id,
        )
        self.assertEqual(child.parent_job_id, parent.job_id)
        with self.assertRaises(JobNotFound):
            self.store.create(
                owner_id="owner-b", environment="native", action="child",
                parent_job_id=parent.job_id,
            )


if __name__ == "__main__":
    unittest.main()
