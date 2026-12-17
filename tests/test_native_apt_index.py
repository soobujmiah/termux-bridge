import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from termux_bridge.native_apt_index import verify_release_index_hash


class ReleaseIndexAttestorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.index = self.root / "Packages.xz"
        self.content = b"package-index-fixture\n"
        self.index.write_bytes(self.content)
        digest = hashlib.sha256(self.content).hexdigest()
        self.release = self.root / "InRelease"
        self.release.write_text(
            "-----BEGIN PGP SIGNED MESSAGE-----\n"
            "Hash: SHA256\n\n"
            "Date: Thu, 17 Dec 2026 10:00:00 UTC\n"
            "Valid-Until: Thu, 24 Dec 2026 10:00:00 UTC\n"
            "Origin: Termux\n"
            "SHA256:\n"
            f" {digest} {len(self.content)} main/binary-aarch64/Packages.xz\n"
            "-----BEGIN PGP SIGNATURE-----\n"
            "fixture-signature\n"
            "-----END PGP SIGNATURE-----\n",
            encoding="utf-8",
        )
        self.keyring = self.root / "trusted.gpg"
        self.keyring.write_bytes(b"test-keyring")
        self.fingerprint = "A" * 40
        self.now = 1797505200

    def tearDown(self):
        self.temp.cleanup()

    def runner(self, returncode=0):
        def run(argv, timeout=10.0):
            return SimpleNamespace(
                returncode=returncode,
                stdout=f"[GNUPG:] VALIDSIG {self.fingerprint} 20261217 0 4 0 1 8 00 {self.fingerprint}\n",
                stderr="",
            )
        return run

    def verify(self, **kwargs):
        run = kwargs.pop("run", self.runner())
        return verify_release_index_hash(
            self.release, self.index,
            release_path="main/binary-aarch64/Packages.xz",
            keyrings=[self.keyring],
            allowed_fingerprints=[self.fingerprint],
            run=run, clock=lambda: self.now, **kwargs,
        )

    def test_exact_signed_release_hash_and_size(self):
        result = self.verify()
        self.assertEqual(result.status, "verified")
        self.assertEqual(result.expected_sha256, hashlib.sha256(self.content).hexdigest())
        self.assertEqual(result.actual_size, len(self.content))
        self.assertEqual(result.signer_fingerprint, self.fingerprint)
        self.assertTrue(result.release_sha256)

    def test_release_swap_after_signature_verification_is_rejected(self):
        def verify_then_swap(path, **_kwargs):
            verified_digest = hashlib.sha256(path.read_bytes()).hexdigest()
            path.write_text(
                path.read_text(encoding="utf-8").replace(
                    "Origin: Termux", "Origin: Untrusted"
                ),
                encoding="utf-8",
            )
            return SimpleNamespace(
                status="verified",
                blockers=(),
                release_sha256=verified_digest,
                signer_fingerprint=self.fingerprint,
            )

        with patch(
            "termux_bridge.native_apt_index.verify_inrelease_signature",
            side_effect=verify_then_swap,
        ):
            result = self.verify()

        self.assertEqual(result.status, "blocked")
        self.assertIn(
            "inrelease_changed_after_signature_verification", result.blockers
        )
        self.assertIsNone(result.expected_sha256)


    def test_signature_failure_blocks_index(self):
        result = self.verify(run=self.runner(returncode=1))
        self.assertEqual(result.status, "blocked")
        self.assertIn("inrelease_signature_verification_failed", result.blockers)

    def test_wrong_signer_blocks_index(self):
        result = verify_release_index_hash(
            self.release, self.index,
            release_path="main/binary-aarch64/Packages.xz",
            keyrings=[self.keyring], allowed_fingerprints=["B" * 40],
            run=self.runner(), clock=lambda: self.now,
        )
        self.assertIn("signing_fingerprint_not_allowlisted", result.blockers)

    def test_hash_mismatch_is_rejected(self):
        self.index.write_bytes(b"tampered")
        result = self.verify()
        self.assertIn("packages_index_sha256_mismatch", result.blockers)

    def test_size_mismatch_is_rejected(self):
        self.index.write_bytes(self.content + b"extra")
        result = self.verify()
        self.assertIn("packages_index_size_mismatch", result.blockers)

    def test_missing_release_entry_is_rejected(self):
        result = verify_release_index_hash(
            self.release, self.index, release_path="main/binary-arm/Packages",
            keyrings=[self.keyring], allowed_fingerprints=[self.fingerprint],
            run=self.runner(), clock=lambda: self.now,
        )
        self.assertIn("release_sha256_entry_missing", result.blockers)

    def test_unsafe_relative_path_is_rejected(self):
        result = verify_release_index_hash(
            self.release, self.index, release_path="../Packages",
            keyrings=[self.keyring], allowed_fingerprints=[self.fingerprint],
            run=self.runner(), clock=lambda: self.now,
        )
        self.assertIn("release_index_path_invalid", result.blockers)

    def test_symlink_index_is_rejected(self):
        link = self.root / "Packages-link"
        link.symlink_to(self.index)
        result = verify_release_index_hash(
            self.release, link, release_path="main/binary-aarch64/Packages.xz",
            keyrings=[self.keyring], allowed_fingerprints=[self.fingerprint],
            run=self.runner(), clock=lambda: self.now,
        )
        self.assertIn("packages_index_missing_or_symlink", result.blockers)


if __name__ == "__main__":
    unittest.main()
