import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from termux_bridge.native_apt_attestor import _run_gpgv, verify_inrelease_signature


class InReleaseAttestorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.release = root / "repo_InRelease"
        self.release.write_text(
            "Date: Thu, 17 Dec 2026 10:00:00 UTC\n"
            "Valid-Until: Thu, 24 Dec 2026 10:00:00 UTC\n"
            "SHA256:\n abcdef 123 Packages\n",
            encoding="utf-8",
        )
        self.keyring = root / "trusted.gpg"
        self.keyring.write_bytes(b"test-keyring")
        self.fingerprint = "A" * 40
        self.now = 1797505200  # 2026-12-17 UTC

    def tearDown(self):
        self.temp.cleanup()

    def runner(self, fingerprint=None, returncode=0):
        value = fingerprint or self.fingerprint
        def run(argv, timeout=10.0):
            self.assertIn("gpgv", argv[0])
            self.assertIn(str(self.keyring), argv)
            return SimpleNamespace(
                returncode=returncode,
                stdout=f"[GNUPG:] VALIDSIG {value} 20261217 0 4 0 1 8 00 {value}\n",
                stderr="",
            )
        return run

    def verify(self, **kwargs):
        return verify_inrelease_signature(
            self.release, keyrings=[self.keyring],
            allowed_fingerprints=[self.fingerprint],
            run=self.runner(), clock=lambda: self.now, **kwargs,
        )

    def test_valid_signature_and_pinned_fingerprint(self):
        result = self.verify()
        self.assertEqual(result.status, "verified")
        self.assertEqual(result.signer_fingerprint, self.fingerprint)
        self.assertEqual(result.blockers, ())

    @patch("termux_bridge.native_apt_attestor.subprocess.run")
    @patch("termux_bridge.native_apt_attestor.os.access", return_value=True)
    @patch("termux_bridge.native_apt_attestor.Path.is_file", return_value=True)
    def test_gpgv_uses_fixed_termux_binary_and_sanitized_environment(
        self, _is_file, _access, mocked_run
    ):
        mocked_run.return_value = SimpleNamespace(returncode=0, stdout="", stderr="")
        _run_gpgv(["gpgv", "--version"])
        args, kwargs = mocked_run.call_args
        self.assertEqual(
            args[0],
            ["/data/data/com.termux/files/usr/bin/gpgv", "--version"],
        )
        self.assertEqual(kwargs["cwd"], "/")
        self.assertEqual(
            kwargs["env"]["PATH"],
            "/data/data/com.termux/files/usr/bin:/system/bin:/system/xbin",
        )
        self.assertNotIn("LD_PRELOAD", kwargs["env"])
        self.assertNotIn("PYTHONPATH", kwargs["env"])


    def test_unpinned_signer_is_rejected(self):
        result = verify_inrelease_signature(
            self.release, keyrings=[self.keyring],
            allowed_fingerprints=["B" * 40],
            run=self.runner(), clock=lambda: self.now,
        )
        self.assertIn("signing_fingerprint_not_allowlisted", result.blockers)

    def test_gpgv_failure_is_rejected(self):
        result = verify_inrelease_signature(
            self.release, keyrings=[self.keyring],
            allowed_fingerprints=[self.fingerprint],
            run=self.runner(returncode=1), clock=lambda: self.now,
        )
        self.assertIn("inrelease_signature_verification_failed", result.blockers)

    def test_expired_release_is_rejected(self):
        result = verify_inrelease_signature(
            self.release, keyrings=[self.keyring],
            allowed_fingerprints=[self.fingerprint],
            run=self.runner(), clock=lambda: 1798200000,
        )
        self.assertIn("release_metadata_expired", result.blockers)

    def test_stale_release_is_rejected(self):
        result = verify_inrelease_signature(
            self.release, keyrings=[self.keyring],
            allowed_fingerprints=[self.fingerprint],
            run=self.runner(), clock=lambda: 1798200000,
            max_age_seconds=3600,
        )
        self.assertIn("release_metadata_stale", result.blockers)

    def test_missing_keyring_or_fingerprint_fails_closed(self):
        result = verify_inrelease_signature(
            self.release, keyrings=[], allowed_fingerprints=[],
            run=self.runner(), clock=lambda: self.now,
        )
        self.assertIn("trusted_apt_keyring_missing", result.blockers)
        self.assertIn("trusted_signing_fingerprint_not_pinned", result.blockers)

    def test_symlinked_release_is_rejected(self):
        link = Path(self.temp.name) / "link_InRelease"
        link.symlink_to(self.release)
        result = verify_inrelease_signature(
            link, keyrings=[self.keyring],
            allowed_fingerprints=[self.fingerprint],
            run=self.runner(), clock=lambda: self.now,
        )
        self.assertIn("inrelease_file_missing_or_symlink", result.blockers)


if __name__ == "__main__":
    unittest.main()
