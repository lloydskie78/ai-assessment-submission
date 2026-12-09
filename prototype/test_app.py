"""Simple tests. No network calls: live mode uses a fake client."""
import unittest

import app


def make_error(name, status_code=None):
    """Fake SDK error: classify() matches on the class name."""
    err = type(name, (Exception,), {})()
    err.status_code = status_code
    return err


class FakeClient:
    """Fails with the given errors in order, then answers normally."""

    def __init__(self, errors):
        self.errors = list(errors)
        self.calls = 0
        self.messages = self  # so client.messages.create(...) works

    def create(self, **kwargs):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        block = type("Block", (), {"text": "fake answer"})()
        return type("Msg", (), {"content": [block]})()


ENV = {"ANTHROPIC_API_KEY": "test-key-not-real", "AI_MODEL": "test-model-name"}


class AppTests(unittest.TestCase):
    def test_role_choice_validation(self):
        self.assertEqual(app.pick_role("1"), "teacher")
        self.assertEqual(app.pick_role("3"), "superintendent")
        for bad in ("", "0", "4", "abc", "-1"):
            self.assertIsNone(app.pick_role(bad), bad)

    def test_mock_reply_differs_per_role(self):
        replies = {role: app.mock_reply(role) for role in app.ROLES}
        self.assertEqual(len(set(replies.values())), 3)
        for role, text in replies.items():
            self.assertIn("MOCK RESPONSE", text)
            self.assertIn(role, text)

    def test_live_mode_without_key_or_model_fails_clearly(self):
        with self.assertRaises(app.ConfigError):
            app.live_reply("teacher", "hello", {})
        with self.assertRaises(app.ConfigError):
            app.live_reply("teacher", "hello", {"ANTHROPIC_API_KEY": "test-key-not-real"})

    def test_retries_transient_errors_then_succeeds(self):
        client = FakeClient([make_error("RateLimitError"), make_error("APIConnectionError")])
        waits = []
        answer = app.live_reply("teacher", "hello", ENV, sleep=waits.append, client=client)
        self.assertEqual(answer, "fake answer")
        self.assertEqual(client.calls, 3)
        self.assertEqual(waits, [1, 2])  # exponential backoff

    def test_auth_error_is_not_retried_and_leaks_nothing(self):
        client = FakeClient([make_error("AuthenticationError")] * 5)
        answer = app.live_reply("teacher", "secret request text", ENV, sleep=lambda s: None, client=client)
        self.assertEqual(client.calls, 1)
        self.assertNotIn("test-key-not-real", answer)
        self.assertNotIn("secret request text", answer)
        self.assertNotIn("Traceback", answer)

    def test_gives_up_after_max_retries(self):
        client = FakeClient([make_error("InternalServerError")] * 10)
        answer = app.live_reply("teacher", "hello", ENV, sleep=lambda s: None, client=client)
        self.assertEqual(client.calls, app.MAX_RETRIES + 1)
        self.assertIn("problem on its side", answer)


if __name__ == "__main__":
    unittest.main()
