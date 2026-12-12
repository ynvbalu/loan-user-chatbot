import os
import unittest
from unittest.mock import Mock, patch

with patch.dict(os.environ, {"OPENAI_API_KEY": "offline-test", "MISTRAL_API_KEY": "offline-test"}):
    from src.core import tools


class TransferTest(unittest.TestCase):
    def setUp(self):
        model = self.enterContext(patch.object(tools, "llm"))
        model.invoke.return_value.content = '{"fromUsername":"Alex","toUsername":"Linda"}'
        self.http = self.enterContext(patch.object(tools, "requests"))

    def transfer(self):
        return tools.transfer_loan.invoke({"input_str": "Transfer loans from Alex to Linda"})

    def test_requires_explicit_true(self):
        for status in (False, None, "true", {"oooStatus": True}):
            with self.subTest(status=status):
                self.http.get.return_value.json.return_value = status
                self.assertIn("Cannot transfer", self.transfer())
                self.http.post.assert_not_called()

    def test_lookup_error_cannot_trigger_transfer(self):
        self.http.get.side_effect = TimeoutError("unavailable")
        with self.assertLogs(tools.logger, level="ERROR"):
            self.assertIn("Failed to transfer", self.transfer())
        self.http.post.assert_not_called()

    def test_confirmed_source_and_backend_recheck(self):
        self.http.get.side_effect = [
            Mock(**{"json.return_value": True}),
            Mock(**{"json.return_value": {"hasLoans": True}}),
        ]
        self.http.post.return_value.status_code = 200
        self.assertIn("Successfully transferred", self.transfer())
        self.http.post.assert_called_once_with(
            tools.LOAN_TRANSFER_API_URL,
            json={"fromUsername": "alex", "toUsername": "linda", "requireSourceOoo": True},
            timeout=10,
        )
