import unittest

from termux_bridge.audit import AuditEvent, redact_text, redact_value


class AuditRedactionTests(unittest.TestCase):
    def test_redacts_common_inline_credentials(self):
        value = "api_key=abc123 Authorization: Bearer eyJhbGciOi.test https://user:pass@example.test"
        result = redact_text(value)
        self.assertNotIn("abc123", result)
        self.assertNotIn("eyJhbGciOi.test", result)
        self.assertNotIn("user:pass", result)
        self.assertIn("[REDACTED]", result)

    def test_redacts_sensitive_mapping_keys_recursively(self):
        value = {
            "client": "agent-1",
            "api_key": "should-not-appear",
            "nested": [{"refresh_token": "also-secret", "status": "ok"}],
        }
        result = redact_value(value)
        self.assertEqual(result["api_key"], "[REDACTED]")
        self.assertEqual(result["nested"][0]["refresh_token"], "[REDACTED]")
        self.assertEqual(result["nested"][0]["status"], "ok")

    def test_audit_event_is_json_ready_and_redacted(self):
        event = AuditEvent(
            request_id="req-1",
            client_id="client-1",
            tool="inspect",
            environment="native",
            policy_decision="allow",
            exit_status="ok",
            duration_ms=12,
            metadata={"authorization": "Bearer secret", "note": "api_key=hidden"},
        )
        result = event.to_dict()
        self.assertEqual(result["metadata"]["authorization"], "[REDACTED]")
        self.assertIn("[REDACTED]", result["metadata"]["note"])
        self.assertEqual(result["request_id"], "req-1")


if __name__ == "__main__":
    unittest.main()
