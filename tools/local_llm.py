"""Local chat transport shared by subtitles, warmup and transcript summaries."""
from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.client import HTTPException
from pathlib import Path


class ModelError(RuntimeError):
    """Connection, configuration or inference failure."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # A local endpoint must not redirect a transcript elsewhere.


def load_config_env(path: Path) -> None:
    """Apply config.env as defaults when running Python directly."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        value = value.strip("'\"")
        if key and value:
            os.environ.setdefault(key, value)


def add_model_args(parser: argparse.ArgumentParser, *, summary: bool = False) -> None:
    provider = os.environ.get("LLM_PROVIDER") or "ollama"
    if provider == "openai":
        model = os.environ.get("OPENAI_MODEL") or "qwen4-35b-a3b-unbound"
    else:
        model = os.environ.get("OLLAMA_MODEL") or "qwen3:8b"
    if summary:
        model = os.environ.get("SUMMARY_MODEL") or model
    parser.set_defaults(provider=provider)
    parser.add_argument("--model", default=model, help="Model name on the configured local server")
    parser.add_argument("--ollama-url", default=os.environ.get("OLLAMA_URL") or "http://127.0.0.1:11434",
                        help="Server address for LLM_PROVIDER=ollama")


class ChatClient:
    def __init__(self, args: argparse.Namespace):
        self.model = args.model
        self.provider = args.provider
        if self.provider == "openai":
            self.name = "Splash"
            self.base = (os.environ.get("OPENAI_BASE_URL") or "http://127.0.0.1:8000/v1").rstrip("/")
            if not re.fullmatch(r"http://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d+)?/v1", self.base):
                raise ModelError("OPENAI_BASE_URL must be a local URL such as http://127.0.0.1:8000/v1")
            self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
        elif self.provider == "ollama":
            self.name = "Ollama"
            self.base = args.ollama_url.rstrip("/")
            self.http = urllib.request.build_opener()
        else:
            raise ModelError("LLM_PROVIDER must be 'ollama' or 'openai' (local Splash)")
        self.supports_think = True

    def _open(self, path: str, timeout: int, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": "application/json"})
        try:
            return self.http.open(req, timeout=timeout)
        except urllib.error.HTTPError as exc:
            detail = exc.read(512).decode("utf-8", "replace").strip()
            if body and "think" in body and "think" in detail.lower():
                self.supports_think = False
                del body["think"]
                return self._open(path, timeout, body)
            raise ModelError(f"{self.name} HTTP {exc.code}: {detail}") from exc
        except (OSError, HTTPException, ValueError) as exc:
            raise ModelError(f"Cannot reach {self.name} at {self.base}: {exc}") from exc

    def preflight(self, num_ctx: int | None = None) -> None:
        """Check the selected alias before sending any transcript text."""
        path = "/models" if self.provider == "openai" else "/api/tags"
        try:
            with self._open(path, 10) as resp:
                catalog = json.load(resp)
            if self.provider == "openai":
                for entry in catalog["data"]:
                    if entry["id"] == self.model:
                        limit = entry.get("context_length") or entry.get("max_model_len")
                        if num_ctx and limit and num_ctx > int(limit):
                            raise ModelError(f"SUMMARY_NUM_CTX {num_ctx} exceeds Splash context {limit}. "
                                             f"Use --num-ctx {limit} or start Splash with a larger --max-context.")
                        return
                raise ModelError(f"Model {self.model} is not served by Splash. Check {self.base}/models")
            names = {m.get(k) for m in catalog["models"] for k in ("name", "model")}
            tagged = self.model if ":" in self.model.rsplit("/", 1)[-1] else self.model + ":latest"
            if self.model not in names and tagged not in names:
                raise ModelError(f"Model {self.model} is not installed in Ollama. Run: ollama pull {self.model}")
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ModelError(f"Cannot read {self.name} model list: {exc}") from exc

    def stream(self, messages: list[dict], options: dict, *, keep_alive: str, timeout: int,
               disable_thinking: bool = True) -> Iterator[dict]:
        """Yield content chunks followed by a single completion record with available metrics."""
        body = {"model": self.model, "messages": messages, "stream": True}
        if self.provider == "openai":
            path = "/chat/completions"
            body.update(stream_options={"include_usage": True}, reasoning_effort="none",
                        max_tokens=options["num_predict"], temperature=options["temperature"])
            for key in ("top_p", "top_k", "repeat_penalty"):
                if key in options:
                    body["repetition_penalty" if key == "repeat_penalty" else key] = options[key]
        else:
            path = "/api/chat"
            body.update(options=options, keep_alive=keep_alive)
            if disable_thinking and self.supports_think:
                body["think"] = False
        try:
            with self._open(path, timeout, body) as resp:
                if self.provider == "openai":
                    yield from _splash_chunks(resp)
                    return
                for line in resp:
                    if line.strip():
                        rec = json.loads(line)
                        if rec.get("error"):
                            raise ModelError(f"Ollama error: {rec['error']}")
                        yield rec
                        if rec.get("done"):
                            return
                raise ModelError("Ollama stream ended before completion")
        except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ModelError(f"Invalid or interrupted {self.name} stream: {exc}") from exc


def _splash_chunks(lines: Iterator[bytes]) -> Iterator[dict]:
    stats = {"done": True}
    for line in lines:
        if not line.startswith(b"data:"):
            continue  # SSE comments, keepalives and event separators
        data = line[5:].strip()
        if data == b"[DONE]":
            if "done_reason" not in stats:
                raise ModelError("Splash stream ended before finish_reason")
            yield stats
            return
        event = json.loads(data)
        if event.get("error"):
            raise ModelError(f"Splash error: {event['error']}")
        for choice in event.get("choices", []):
            text = choice.get("delta", {}).get("content")
            if text:
                yield {"message": {"content": text}}
            if choice.get("finish_reason"):
                stats["done_reason"] = choice["finish_reason"]
        usage = event.get("usage")
        if usage:
            stats["prompt_eval_count"] = usage["prompt_tokens"]
            stats["eval_count"] = usage["completion_tokens"]
        elapsed = event.get("timings", {}).get("predicted_ms")
        if elapsed is not None:
            stats["eval_duration"] = round(elapsed * 1_000_000)
    raise ModelError("Splash stream ended before [DONE]")
