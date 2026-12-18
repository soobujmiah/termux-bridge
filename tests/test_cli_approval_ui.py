import contextlib
import io
import unittest
from unittest.mock import patch

from termux_bridge.cli import main


class ApprovalUiSmokeCommandTests(unittest.TestCase):
    def test_acceptance_reports_pass_without_creating_approval(self):
        output = io.StringIO()
        with patch("termux_bridge.termux_confirmation.TermuxDialogConfirmation") as dialog:
            dialog.return_value.return_value = True
            with contextlib.redirect_stdout(output):
                result = main(["approval-ui-test"])
        self.assertEqual(result, 0)
        self.assertIn("no command was executed", output.getvalue())
        prompt = dialog.return_value.call_args.args[0]
        self.assertEqual(prompt["operation"], "confirmation-ui-smoke-test")
        self.assertIn("no approval will be stored", prompt["plan"]["notice"].lower())

    def test_cancel_or_missing_dialog_fails_without_side_effect(self):
        output = io.StringIO()
        with patch("termux_bridge.termux_confirmation.TermuxDialogConfirmation") as dialog:
            dialog.return_value.return_value = False
            with contextlib.redirect_stderr(output):
                result = main(["approval-ui-test"])
        self.assertEqual(result, 1)
        self.assertIn("no command was executed", output.getvalue())


if __name__ == "__main__":
    unittest.main()
