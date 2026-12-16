import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from termux_bridge.cli import main
from termux_bridge.device_identity import DeviceKeyStatus


class DeviceIdentityCliTests(unittest.TestCase):
    def test_status_reports_missing_device_key(self):
        with patch("termux_bridge.cli.TermuxKeystore") as keystore:
            keystore.return_value.status.return_value = DeviceKeyStatus(
                False, "termux-bridge-device-v1"
            )
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["device-identity", "status"])
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(output.getvalue())["available"])
        keystore.return_value.generate.assert_not_called()

    def test_init_requires_exact_local_confirmation(self):
        with patch("termux_bridge.cli.TermuxKeystore") as keystore, \
             patch("builtins.input", return_value="no"):
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["device-identity", "init"])
        self.assertEqual(code, 1)
        keystore.return_value.generate.assert_not_called()

    def test_init_generates_only_after_exact_local_confirmation(self):
        status = DeviceKeyStatus(
            True, "termux-bridge-device-v1", "EC", 256, True, False,
            {"kty": "EC", "crv": "P-256", "x": "AA", "y": "Ag", "alg": "ES256", "use": "sig"},
        )
        with patch("termux_bridge.cli.TermuxKeystore") as keystore, \
             patch("builtins.input", return_value="CREATE TERMUX BRIDGE DEVICE KEY"):
            keystore.return_value.generate.return_value = status
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["device-identity", "init"])
        self.assertEqual(code, 0)
        keystore.return_value.generate.assert_called_once_with()
        self.assertTrue(json.loads(output.getvalue())["inside_secure_hardware"])


if __name__ == "__main__":
    unittest.main()
