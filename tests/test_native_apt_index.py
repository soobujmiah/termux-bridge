import hashlib
import tempfile
import unittest
from pathlib import Path

from termux_bridge.native_apt_index import verify_release_index_hash


class ReleaseIndexAttestorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.index = self.root / "Packages.xz"
        self.content = b"package-index-fixture\\n"
        self.index.write_bytes(self.content)
        digest = hashlib.sha256(self.content).hexdigest()
        self.release = self.root / "InRelease"
        self.release.write_text(
            "-----BEGIN PGP SIGNED MESSAGE-----\\n"
            "Hash: SHA256\\n\\n"
            "Origin: Termux\\n"
            "SHA256:\\n"
            f" {digest} {len(self.content)} main/binary-aarch64/Packages.xz\\n"
            "-----BEGIN PGP SIGNATURE-----\\n"
            "fixture-signature\\n"
            "-----END PGP SIGNATURE-----\\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def verify(self, **kwargs):
        return verify_release_index_hash(
            self.release, self.index,
            release_path="main/binary-aarch64/Packages.xz",
            signature_verified=True, **kwargs,
        )

    def test_exact_signed_release_hash_and_size(self):
        result = self.verify()
        self.assertEqual(result.status, "verified")
        self.assertEqual(result.expected_sha256, hashlib.sha256(self.content).hexdigest())
        self.assertEqual(result.actual_size, len(self.content))

    def test_signature_attestation_is_mandatory(self):
        result = verify_release_index_hash(
            self.release, self.index,
            release_path="main/binary-aarch64/Packages.xz",
            signature_verified=False,
        )
        self.assertIn("inrelease_signature_not_verified", result.blockers)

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
            signature_verified=True,
        )
        self.assertIn("release_sha256_entry_missing", result.blockers)

    def test_unsafe_relative_path_is_rejected(self):
        result = verify_release_index_hash(
            self.release, self.index, release_path="../Packages",
            signature_verified=True,
        )
        self.assertIn("release_index_path_invalid", result.blockers)

    def test_symlink_index_is_rejected(self):
        link = self.root / "Packages-link"
        link.symlink_to(self.index)
        result = verify_release_index_hash(
            self.release, link,
            release_path="main/binary-aarch64/Packages.xz",
            signature_verified=True,
        )
        self.assertIn("packages_index_missing_or_symlink", result.blockers)


if __name__ == "__main__":
    unittest.main()
