"""No network here. We use a dummy credential and stop at the Google SDK."""
import unittest
from unittest.mock import patch
import json

from google.genai import types
from pydantic import SecretStr

from agent.gemini import Gemini, MODEL, fixtures


class ProviderGuard(unittest.TestCase):
    def test_structure_and_limits(self):
        # Supply a local fixture at the SDK boundary to check LangChain's parsing.
        # This test is deliberately separate from the report of actual API calls.
        cases, _, allowed = fixtures()
        self.assertEqual(len(allowed), 9)
        row = dict(issue="Washer leaking", landmark="Gate 5", slot="09:00",
                   intent="visit", urgent=False, uncertain=False, question=None)
        data = types.GenerateContentResponse(
            candidates=[types.Candidate(content=types.Content(role="model",
                parts=[types.Part(text=json.dumps(row))]), finish_reason="STOP")],
            model_version=MODEL, usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=100, candidates_token_count=50, total_token_count=150))
        with patch("google.genai.models.Models.generate_content", return_value=data) as api:
            live = Gemini(SecretStr("test-only"), allowed)
            reply = {"reply": cases[4][1]}
            self.assertEqual(live.invoke(reply).model_dump(), row)
            self.assertEqual(live.evidence["model"], MODEL)
            config = api.call_args.kwargs["config"]
            self.assertEqual(config.http_options.retry_options.attempts, 1)
            self.assertEqual(config.response_mime_type, "application/json")
            self.assertIn("slot", config.response_json_schema["properties"])
            for refused in [reply, {"reply": "arbitrary input"}]:
                with self.assertRaises(RuntimeError):
                    live.invoke(refused)
            self.assertEqual(api.call_count, 1)

    def test_quota_stops_the_run(self):
        _, _, allowed = fixtures()
        with patch("google.genai.models.Models.generate_content",
                   side_effect=RuntimeError("429")) as api:
            live = Gemini(SecretStr("test-only"), allowed)
            for reply in allowed[:2]:
                with self.assertRaises(RuntimeError):
                    live.invoke({"reply": reply})
            self.assertEqual(api.call_count, 1)
            self.assertEqual(live.failure, "HTTP 429")
