import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from termux_bridge.native_apt_metadata import (
    CommandResult, _native_command_environment, _run, resolve_native_apt_metadata,
)


class NativeAptMetadataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.lists = Path(self.temp.name) / "lists"
        self.lists.mkdir()
        release = self.lists / "example_InRelease"
        release.write_text("fixture", encoding="utf-8")
        self.now = release.stat().st_mtime + 100

    def tearDown(self):
        self.temp.cleanup()

    def run_factory(self, *, config=None, policy=None, simulation=None):
        responses = {
            "apt-config": config or CommandResult(0, 'Acquire::AllowInsecureRepositories "false";\\n'),
            "apt-cache": policy or CommandResult(0, """git:
  Installed: (none)
  Candidate: 2.50.0
  Version table:
     2.50.0 500
        500 https://packages.example/termux stable/main aarch64 Packages
"""),
            "apt-get": simulation or CommandResult(0, """Inst git (2.50.0 stable [aarch64])
Need to get 1024 B of archives.
After this operation, 4096 B of additional disk space will be used.
"""),
        }
        def runner(argv, timeout=12.0):
            return responses[argv[0]]
        return runner

    def resolve(self, **kwargs):
        return resolve_native_apt_metadata(
            ["git"], prefix="/data/data/com.termux/files/usr",
            run=self.run_factory(**kwargs), lists_dir=self.lists,
            clock=lambda: self.now,
            disk_usage=lambda path: SimpleNamespace(free=10_000_000),
        )

    def test_resolves_candidate_origin_dependencies_and_storage_without_approval(self):
        result = self.resolve()
        self.assertEqual(result.version_status, "candidate_versions_observed")
        self.assertEqual(result.resolved_packages[0].version, "2.50.0")
        self.assertEqual(result.source_origins, ("https://packages.example/termux",))
        self.assertEqual(result.download_bytes, 1024)
        self.assertEqual(result.additional_disk_bytes, 4096)
        self.assertEqual(result.available_disk_bytes, 10_000_000)
        self.assertFalse(result.approval_eligible)
        self.assertIn("cryptographic_repository_provenance_not_attested", result.blockers)

    def test_insecure_apt_configuration_blocks_metadata(self):
        result = self.resolve(config=CommandResult(
            0, 'Acquire::AllowInsecureRepositories "true";\\n'
        ))
        self.assertIn("apt_insecure_repository_option_enabled", result.blockers)
        self.assertFalse(result.approval_eligible)

    def test_stale_release_metadata_blocks(self):
        result = resolve_native_apt_metadata(
            ["git"], prefix="/data/data/com.termux/files/usr",
            run=self.run_factory(), lists_dir=self.lists,
            clock=lambda: self.now + 8 * 24 * 3600,
            disk_usage=lambda path: SimpleNamespace(free=10_000_000),
        )
        self.assertIn("apt_metadata_stale", result.blockers)

    def test_missing_candidate_or_origin_blocks(self):
        result = self.resolve(policy=CommandResult(0, "git:\\n  Candidate: (none)\\n"))
        self.assertIn("candidate_or_repository_origin_unresolved", result.blockers)

    def test_failed_simulation_blocks_dependency_and_storage_claims(self):
        result = self.resolve(simulation=CommandResult(100, "", "failed"))
        self.assertEqual(result.dependency_status, "unresolved")
        self.assertIsNone(result.download_bytes)
        self.assertIn("apt_dependency_simulation_failed", result.blockers)

    def test_missing_size_lines_blocks_estimates(self):
        result = self.resolve(simulation=CommandResult(0, "Inst git (2.50.0 stable)\\n"))
        self.assertIn("storage_or_download_estimate_unavailable", result.blockers)

    def test_insufficient_storage_is_reported(self):
        result = resolve_native_apt_metadata(
            ["git"], prefix="/data/data/com.termux/files/usr",
            run=self.run_factory(), lists_dir=self.lists,
            clock=lambda: self.now,
            disk_usage=lambda path: SimpleNamespace(free=10),
        )
        self.assertIn("insufficient_available_storage", result.blockers)

    def test_shell_injection_and_invalid_prefix_are_rejected(self):
        with self.assertRaises(ValueError):
            resolve_native_apt_metadata(
                ["git; id"], prefix="/tmp", run=self.run_factory(),
                lists_dir=self.lists, clock=lambda: self.now,
            )
        with self.assertRaises(ValueError):
            resolve_native_apt_metadata(
                ["git"], prefix="relative", run=self.run_factory(),
                lists_dir=self.lists, clock=lambda: self.now,
            )

    def test_parses_kilobyte_and_megabyte_simulation_sizes(self):
        result = self.resolve(simulation=CommandResult(
            0,
            "Inst git (2.50.0 stable [aarch64])\\n"
            "Need to get 1.5 MB of archives.\\n"
            "After this operation, 2.25 MiB of additional disk space will be used.\\n",
        ))
        self.assertEqual(result.download_bytes, 1_500_000)
        self.assertEqual(result.additional_disk_bytes, int(2.25 * 1024 * 1024))

    def test_plan_digest_is_deterministic(self):
        self.assertEqual(self.resolve().plan_digest, self.resolve().plan_digest)

    def test_command_environment_excludes_ambient_execution_overrides(self):
        with patch.dict("os.environ", {
            "PREFIX": "/data/data/com.termux/files/usr",
            "PATH": "/tmp/attacker",
            "LD_PRELOAD": "/tmp/evil.so",
            "APT_CONFIG": "/tmp/evil.conf",
            "PYTHONPATH": "/tmp/evil",
            "TERMUX_VERSION": "0.119",
        }, clear=True):
            env = _native_command_environment()
        self.assertEqual(env["PATH"], "/data/data/com.termux/files/usr/bin:/system/bin:/system/xbin")
        self.assertNotIn("LD_PRELOAD", env)
        self.assertNotIn("APT_CONFIG", env)
        self.assertNotIn("PYTHONPATH", env)

    def test_run_uses_sanitized_environment_and_fixed_working_directory(self):
        with patch("termux_bridge.native_apt_metadata.subprocess.run") as mocked:
            mocked.return_value = SimpleNamespace(returncode=0, stdout="ok", stderr="")
            _run(["apt-config", "dump"])
        kwargs = mocked.call_args.kwargs
        self.assertEqual(kwargs["cwd"], "/")
        self.assertNotIn("LD_PRELOAD", kwargs["env"])
        self.assertNotIn("APT_CONFIG", kwargs["env"])


if __name__ == "__main__":
    unittest.main()
