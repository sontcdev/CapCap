import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from translation.orchestrator import TranslationOrchestrator


class MemoraTranslationTests(unittest.TestCase):
    @patch.dict(os.environ, {"OPENAI_PROVIDER": "memora", "MEMORA_API_KEY": "test-key"}, clear=True)
    @patch("translation.providers.gemini_polisher.OpenAI")
    def test_translates_text_without_rewriting_cue_headers(self, openai):
        client = openai.return_value
        create = client.chat.completions.create
        create.return_value = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content="1. API gateway đã trả về HTTP 502 cho yêu cầu này.\n2. Thử lại."
        ))])
        source = "\ufeff7\r\n00:00:00,000 --> 00:00:00,200\r\nGateway error\r\n\r\n8\r\n00:00:00,250 --> 00:00:01,100\r\nRetry\r\n"

        orchestrator = TranslationOrchestrator()
        result = orchestrator.translate_srt(source, src_lang="en", target_lang="vi")

        self.assertTrue(result.success, result.errors)
        openai.assert_called_once_with(api_key="test-key", base_url="https://translate.memora.io.vn/v1")
        payload = create.call_args.kwargs
        self.assertEqual(payload["model"], "muse-chat/gemini-3.8-flash-high")
        self.assertNotIn("reasoning_effort", payload)
        self.assertIn("Respond in Vietnamese, follow ASD-STE100, and preserve English IT terms.",
                      payload["messages"][0]["content"])
        self.assertEqual(orchestrator.result_to_srt(result),
                         "7\n00:00:00,000 --> 00:00:00,200\n"
                         "API gateway đã trả về HTTP 502 cho yêu cầu này.\n\n"
                         "8\n00:00:00,250 --> 00:00:01,100\nThử lại.\n")

    @patch.dict(os.environ, {"OPENAI_PROVIDER": "memora"}, clear=True)
    def test_missing_key_cannot_fall_back_to_google(self):
        orchestrator = TranslationOrchestrator()
        with patch.object(orchestrator.google_web, "translate_batch") as google:
            result = orchestrator.translate_srt("1\n00:00:00,000 --> 00:00:01,000\nRetry")
        self.assertFalse(result.success)
        self.assertIn("MEMORA_API_KEY", result.errors[0])
        google.assert_not_called()


    @patch.dict(os.environ, {"OPENAI_PROVIDER": "memora", "MEMORA_API_KEY": "test-key"}, clear=True)
    @patch("translation.providers.gemini_polisher.OpenAI")
    def test_rejects_invalid_time_before_calling_api(self, openai):
        orchestrator = TranslationOrchestrator()
        result = orchestrator.translate_srt("1\n00:00:02,000 --> 00:00:01,000\nRetry")
        self.assertFalse(result.success)
        self.assertEqual(result.stage, "input")
        openai.assert_not_called()


if __name__ == "__main__":
    unittest.main()
