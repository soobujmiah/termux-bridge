import json
import os
from pathlib import Path
import tempfile
import unittest

from termux_bridge.device_identity import TermuxKeystore, TermuxKeystoreError


class TermuxKeystoreTests(unittest.TestCase):
    def make_fake_cli(self, directory, *, hardware=True):
        root = Path(directory)
        state = root / "keystore.json"
        script = root / "termux-keystore"
        script.write_text(
            "#!/usr/bin/env python3\n"
            "import base64, json, os, sys\n"
            f"state = {str(state)!r}\n"
            f"hardware = {hardware!r}\n"
            "args = sys.argv[1:]\n"
            "def read():\n"
            "    try:\n"
            "        return json.load(open(state, encoding='utf-8'))\n"
            "    except FileNotFoundError:\n"
            "        return []\n"
            "if args[:2] == ['list', '-d']:\n"
            "    print(json.dumps(read()))\n"
            "elif args and args[0] == 'generate':\n"
            "    json.dump([{'alias': args[1], 'algorithm': 'EC', 'size': 256, "
            "'inside_secure_hardware': hardware, "
            "'user_authentication': {'required': False}, "
            "'x': '01', 'y': '02'}], open(state, 'w', encoding='utf-8'))\n"
            "elif args and args[0] == 'sign':\n"
            "    sys.stdin.buffer.read()\n"
            "    sys.stdout.buffer.write(b'fake-der-signature')\n"
            "else:\n"
            "    sys.exit(2)\n",
            encoding="utf-8",
        )
        script.chmod(0o700)
        return str(script)

    def test_status_reports_missing_key_without_creating_one(self):
        with tempfile.TemporaryDirectory() as directory:
            cli = self.make_fake_cli(directory)
            status = TermuxKeystore(executable=cli).status()
        self.assertFalse(status.available)

    def test_generate_creates_p256_key_and_returns_public_jwk(self):
        with tempfile.TemporaryDirectory() as directory:
            cli = self.make_fake_cli(directory)
            status = TermuxKeystore(executable=cli).generate()
        self.assertTrue(status.available)
        self.assertEqual(status.algorithm, "EC")
        self.assertEqual(status.key_size, 256)
        self.assertTrue(status.inside_secure_hardware)
        self.assertEqual(status.public_jwk["crv"], "P-256")
        self.assertEqual(status.public_jwk["alg"], "ES256")

    def test_sign_uses_android_keystore_and_returns_der_signature_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            cli = self.make_fake_cli(directory)
            keystore = TermuxKeystore(executable=cli)
            keystore.generate()
            signature = keystore.sign(b"termux-bridge-proof")
        self.assertEqual(signature, b"fake-der-signature")

    def test_production_signing_rejects_software_backed_key(self):
        with tempfile.TemporaryDirectory() as directory:
            cli = self.make_fake_cli(directory, hardware=False)
            keystore = TermuxKeystore(executable=cli)
            keystore.generate()
            with self.assertRaisesRegex(TermuxKeystoreError, "not_hardware_backed"):
                keystore.sign(b"proof")

    def test_sign_rejects_missing_key_and_oversized_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            cli = self.make_fake_cli(directory)
            keystore = TermuxKeystore(executable=cli)
            with self.assertRaisesRegex(TermuxKeystoreError, "not_initialized"):
                keystore.sign(b"proof")
            with self.assertRaises(ValueError):
                keystore.sign(b"x" * 65537)


    def test_keystore_command_output_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "termux-keystore"
            script.write_text(
                "#!/usr/bin/env python3\\n"
                "print('x' * 2048)\\n",
                encoding="utf-8",
            )
            script.chmod(0o700)
            keystore = TermuxKeystore(
                executable=str(script), max_output_bytes=256
            )
            with self.assertRaisesRegex(TermuxKeystoreError, "output_limit_exceeded"):
                keystore.status()

    def test_keystore_command_timeout_is_enforced(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "termux-keystore"
            script.write_text(
                "#!/usr/bin/env python3\\n"
                "import time\\n"
                "time.sleep(3)\\n",
                encoding="utf-8",
            )
            script.chmod(0o700)
            keystore = TermuxKeystore(
                executable=str(script), timeout_seconds=0.1
            )
            with self.assertRaisesRegex(TermuxKeystoreError, "timeout"):
                keystore.status()

    def test_invalid_alias_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            cli = self.make_fake_cli(directory)
            with self.assertRaises(ValueError):
                TermuxKeystore(executable=cli, alias="../bad")


if __name__ == "__main__":
    unittest.main()
