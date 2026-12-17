import tempfile
import time
import unittest
from pathlib import Path

from termux_bridge.job_executor import NativeJobExecutor
from termux_bridge.jobs import JobState, JobStore
from termux_bridge.native_terminal import NativeTerminalExecutor


class NativeJobExecutorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = JobStore(self.root / "jobs.sqlite3", max_log_bytes_per_job=4096)
        self.terminal = NativeTerminalExecutor(enabled=True, shell_path="/bin/sh",
                                               default_cwd=str(self.root))
        self.executor = NativeJobExecutor(self.store, self.terminal, max_timeout_seconds=3600)

    def tearDown(self):
        self.executor.close()
        self.temp.cleanup()

    def wait_terminal(self, job_id, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = self.executor.get(job_id)
            if job["state"] in {"succeeded", "failed", "cancelled", "timed_out", "interrupted"}:
                return job
            time.sleep(0.02)
        self.fail("job did not reach a terminal state")

    def test_job_executes_and_persists_bounded_logs(self):
        submitted = self.executor.submit("printf 'job-output'; printf 'job-error' >&2")
        job = self.wait_terminal(submitted["job_id"])
        self.assertEqual(job["state"], JobState.SUCCEEDED.value)
        self.assertEqual(job["exit_code"], 0)
        logs = self.executor.logs(submitted["job_id"])
        self.assertEqual("".join(item["content"] for item in logs if item["stream"] == "stdout"),
                         "job-output")
        self.assertEqual("".join(item["content"] for item in logs if item["stream"] == "stderr"),
                         "job-error")
        reopened = JobStore(self.root / "jobs.sqlite3").get(
            submitted["job_id"], owner_id="device-owner")
        self.assertEqual(reopened.state, "succeeded")

    def test_nonzero_exit_is_failed(self):
        submitted = self.executor.submit("exit 7")
        job = self.wait_terminal(submitted["job_id"])
        self.assertEqual(job["state"], "failed")
        self.assertEqual(job["exit_code"], 7)
        self.assertEqual(job["error_code"], "command_failed")

    def test_timeout_terminates_job(self):
        submitted = self.executor.submit("sleep 10", timeout_seconds=0.1)
        job = self.wait_terminal(submitted["job_id"])
        self.assertEqual(job["state"], "timed_out")
        self.assertEqual(job["error_code"], "job_timeout")

    def test_cancel_terminates_running_job(self):
        submitted = self.executor.submit("sh -c 'trap \"\" TERM; sleep 10' & wait")
        self.executor.cancel(submitted["job_id"])
        job = self.wait_terminal(submitted["job_id"])
        self.assertEqual(job["state"], "cancelled")


    def test_restart_marks_stale_running_job_interrupted(self):
        stale = self.store.create(owner_id="device-owner", environment="native", action="shell")
        self.store.transition(stale.job_id, owner_id="device-owner", state=JobState.RUNNING)
        self.executor.close()
        self.executor = NativeJobExecutor(self.store, self.terminal, max_timeout_seconds=3600)
        recovered = self.executor.get(stale.job_id)
        self.assertEqual(recovered["state"], JobState.INTERRUPTED.value)
        self.assertEqual(recovered["error_code"], "bridge_restarted_process_state_unknown")
        self.assertIn("may still be running", self.executor.logs(stale.job_id)[-1]["content"])

    def test_only_one_executor_can_own_a_job_store(self):
        with self.assertRaises(RuntimeError):
            NativeJobExecutor(self.store, self.terminal, max_timeout_seconds=3600)

    def test_rejects_missing_working_directory(self):
        with self.assertRaises(ValueError):
            self.executor.submit("true", cwd=str(self.root / "missing"))

    def test_rejects_invalid_timeout(self):
        with self.assertRaises(ValueError):
            self.executor.submit("true", timeout_seconds=3601)


if __name__ == "__main__":
    unittest.main()
