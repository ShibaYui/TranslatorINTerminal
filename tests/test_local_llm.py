"""Exercise the local HTTP protocols without a model, network or audio device."""

import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import live_subs
from tools import summarize_local


MODEL = "qwen4-35b-a3b-unbound"
BASE = "http://127.0.0.1:8000/v1"
ENV = {"LLM_PROVIDER": "openai", "OPENAI_BASE_URL": BASE + "/", "OPENAI_MODEL": MODEL,
       "SUMMARY_MODEL": "", "SUMMARY_NUM_CTX": "32768", "WHISPER_LANG": "en,ja"}


def models(name: str = MODEL, context: int = 65536) -> io.BytesIO:
    return io.BytesIO(json.dumps({"data": [{"id": name, "context_length": context}]}).encode())


def stream() -> io.BytesIO:
    return io.BytesIO(
        b': keepalive\n\ndata: {"choices":[{"delta":{"reasoning_content":"private"}}]}\n\n'
        b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\n'
        b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
        b'data: {"choices":[],"usage":{"prompt_tokens":16,"completion_tokens":1}}\n\n'
        b'data: [DONE]\n\n'
    )


class LocalModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.output = io.StringIO()
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(redirect_stderr(self.output))
        stack.enter_context(redirect_stdout(self.output))
        stack.enter_context(patch.dict(os.environ, ENV, clear=True))
        self.http = stack.enter_context(patch.object(urllib.request.OpenerDirector, "open"))
        self.source = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "sample.txt"
        self.source.write_text("[00:00:01] Welcome to the meeting.", encoding="utf-8")
        self.summary = self.source.with_name("sample-summary.md")

    def summarize(self, *args: str) -> int:
        with patch.object(sys, "argv", ["summarize_local.py", str(self.source), *args]):
            return summarize_local.main()

    def warm(self, *args: str) -> int:
        with patch.object(sys, "argv", ["live_subs.py", "--warm-only", *args]):
            return live_subs.main()

    def test_warm_uses_selected_local_model_and_protocol(self) -> None:
        self.http.side_effect = [models("alternate"), stream()]
        self.assertEqual(self.warm("--model", "alternate"), 0, self.output.getvalue())
        listing, chat = [call.args[0] for call in self.http.call_args_list]
        self.assertEqual(listing.full_url, BASE + "/models")
        self.assertEqual(chat.full_url, BASE + "/chat/completions")
        payload = json.loads(chat.data)
        self.assertEqual(payload["model"], "alternate")
        self.assertEqual(payload["reasoning_effort"], "none")
        self.assertTrue(payload["stream"])
        self.assertTrue({"think", "keep_alive", "options"}.isdisjoint(payload))

    def test_subtitles_show_content_only_and_report_real_token_counts(self) -> None:
        self.http.side_effect = [models(), stream()]
        with patch.object(sys, "argv", ["live_subs.py"]):
            client = live_subs.ChatClient(live_subs.parse_args())
        client.preflight()
        translator = live_subs.Translator(client, "Translate this.")
        chunks = list(translator.translate("Bonjour", []))
        self.assertEqual([v for kind, v in chunks if kind == "delta"], ["Hello"])
        self.assertEqual(chunks[-1], ("stats", {"prompt_tokens": 16, "eval_tokens": 1, "eval_s": None}))

    def test_summary_shares_the_model_unless_overridden(self) -> None:
        for override in ("", "other"):
            with self.subTest(override=override):
                os.environ["SUMMARY_MODEL"] = override
                self.http.side_effect = [models(override or MODEL), stream()]
                self.assertEqual(self.summarize(), 0, self.output.getvalue())
                payload = json.loads(self.http.call_args.args[0].data)
                self.assertEqual(payload["model"], override or MODEL)
                self.assertEqual(payload["max_tokens"], 8192)
                self.assertNotIn("options", payload)
                text = self.summary.read_text(encoding="utf-8")
                self.assertTrue(text.startswith("Hello\n"))
                self.assertIn("via Splash", text)
                self.assertNotIn("private", text)

    def test_bad_stream_does_not_replace_last_summary(self) -> None:
        self.summary.write_text("previous", encoding="utf-8")
        for ending, message in [(b"", "before [DONE]"),
                                (b'data: {"error":{"message":"no memory"}}\n\ndata: [DONE]\n\n', "no memory"),
                                (b'data: [DONE]\n\n', "before finish_reason")]:
            with self.subTest(ending=ending):
                partial = b'data: {"choices":[{"delta":{"content":"Partial"}}]}\n\n'
                self.http.side_effect = [models(), io.BytesIO(partial + ending)]
                self.assertEqual(self.summarize(), 1)
                self.assertIn(message, self.output.getvalue())
                self.assertEqual(self.summary.read_text(encoding="utf-8"), "previous")

    def test_missing_model_rejected_before_chat(self) -> None:
        self.http.return_value = models("unknown")
        self.assertEqual(self.warm(), 1)
        self.assertIn("is not served by Splash", self.output.getvalue())
        self.assertEqual(self.http.call_count, 1)

    def test_summary_checks_context_but_plan_remains_offline(self) -> None:
        self.http.return_value = models(context=32768)
        self.assertEqual(self.summarize("--plan", "--num-ctx", "65536"), 0)
        self.http.assert_not_called()
        self.assertEqual(self.summarize("--num-ctx", "65536"), 1)
        self.assertIn("exceeds Splash context 32768", self.output.getvalue())
        self.assertFalse(self.summary.exists())

    def test_only_local_splash_can_receive_text(self) -> None:
        for url in ("https://example.com/v1", "http://127.0.0.1@outside.example/v1", "http://localhost.example/v1"):
            with self.subTest(url=url):
                os.environ["OPENAI_BASE_URL"] = url
                self.assertEqual(self.warm(), 1)
                self.http.assert_not_called()
        self.assertEqual(self.warm("--no-translate"), 0)

    def test_ollama_summary_accepts_latest_tag_and_retries_without_think(self) -> None:
        os.environ.update(LLM_PROVIDER="", SUMMARY_MODEL="", OLLAMA_MODEL="old", OLLAMA_URL="http://localhost:11434")
        self.http.side_effect = [
            io.BytesIO(b'{"models":[{"name":"old:latest"}]}'),
            urllib.error.HTTPError("http://localhost:11434/api/chat", 400, "unsupported", {},
                                   io.BytesIO(b'model does not support thinking')),
            io.BytesIO(b'{"message":{"content":"Summary"},"done":false}\n{"done":true}\n'),
        ]
        self.assertEqual(self.summarize("--num-ctx", "32768"), 0, self.output.getvalue())
        first, retry = [json.loads(call.args[0].data) for call in self.http.call_args_list[1:]]
        self.assertFalse(first["think"])
        self.assertNotIn("think", retry)
        self.assertEqual(retry["options"]["num_ctx"], 32768)
        self.assertEqual(retry["keep_alive"], "5m")
        self.assertIn("old via Ollama", self.summary.read_text(encoding="utf-8"))
