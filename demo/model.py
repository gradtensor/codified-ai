"""Model clients: offline mock extractor, or an OpenAI-compatible chat API."""

from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any

from demo.config import (
    CHARS_PER_TOKEN,
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    MOCK_ERROR_RATE,
    USD_PER_MILLION_TOKENS,
)
from demo.extract import extract_invoice


EXTRACT_PROMPT = """Extract invoice fields from the plain-text invoice below.
OCR is already done. Return only JSON with keys:
vendor_name, invoice_number, invoice_date (YYYY-MM-DD), currency (3 letters),
subtotal, tax_total, total, line_items (array of description, qty, unit_price, amount).
Numbers must be JSON numbers, not strings.

INVOICE:
"""


def estimate_tokens(text: str) -> int:
    return max(1, int(len(text) / CHARS_PER_TOKEN))


def estimate_cost_usd(prompt_tokens: int, completion_tokens: int) -> float:
    return (prompt_tokens + completion_tokens) * USD_PER_MILLION_TOKENS / 1_000_000


class ModelResult:
    def __init__(
        self,
        output: dict[str, Any] | None,
        raw: str,
        latency_ms: float,
        prompt_tokens: int,
        completion_tokens: int,
        error: str | None = None,
    ) -> None:
        self.output = output
        self.raw = raw
        self.latency_ms = latency_ms
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.error = error


class MockModel:
    """Deterministic rule-based extractor with injected invoice-level errors."""

    name = "mock-rule-extractor"
    version = "offline-1"
    kind = "mock"

    def __init__(self, error_rate: float = MOCK_ERROR_RATE) -> None:
        self.error_rate = error_rate

    def extract(self, text: str) -> ModelResult:
        t0 = time.perf_counter()
        output = extract_invoice(text)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        bucket = int(digest[:8], 16) / 0xFFFFFFFF
        if bucket < self.error_rate:
            # One field wrong, usually without breaking every invariant.
            choice = int(digest[8:10], 16) % 3
            if choice == 0:
                output["vendor_name"] = (output.get("vendor_name") or "Unknown") + " X"
            elif choice == 1:
                output["invoice_number"] = (output.get("invoice_number") or "NA") + "-ERR"
            else:
                output["currency"] = "XXX" if output.get("currency") != "XXX" else "ZZZ"
        raw = json.dumps(output, sort_keys=True)
        latency_ms = (time.perf_counter() - t0) * 1000
        prompt_tokens = estimate_tokens(EXTRACT_PROMPT + text)
        completion_tokens = estimate_tokens(raw)
        return ModelResult(output, raw, latency_ms, prompt_tokens, completion_tokens)

    def complete(self, prompt: str) -> ModelResult:
        """Offline stand-in used only if a caller asks the mock to write text."""
        t0 = time.perf_counter()
        raw = ""
        latency_ms = (time.perf_counter() - t0) * 1000
        return ModelResult(None, raw, latency_ms, estimate_tokens(prompt), 0, error="mock cannot write free-form code")


class OpenAIModel:
    kind = "openai"

    def __init__(self) -> None:
        from openai import OpenAI

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        base_url = os.environ.get("OPENAI_BASE_URL") or DEFAULT_BASE_URL
        self.model = os.environ.get("MODEL") or DEFAULT_MODEL
        self.name = self.model
        self.version = self.model
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def extract(self, text: str) -> ModelResult:
        return self._chat(EXTRACT_PROMPT + text, parse_json=True)

    def complete(self, prompt: str) -> ModelResult:
        return self._chat(prompt, parse_json=False)

    def _chat(self, prompt: str, parse_json: bool) -> ModelResult:
        t0 = time.perf_counter()
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                temperature=0,
                messages=[
                    {"role": "system", "content": "You are a precise information extraction system."},
                    {"role": "user", "content": prompt},
                ],
            )
            raw = resp.choices[0].message.content or ""
            usage = resp.usage
            prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or estimate_tokens(prompt))
            completion_tokens = int(getattr(usage, "completion_tokens", 0) or estimate_tokens(raw))
            output = None
            error = None
            if parse_json:
                output = _parse_json_object(raw)
                if output is None:
                    error = "model did not return JSON"
            latency_ms = (time.perf_counter() - t0) * 1000
            return ModelResult(output, raw, latency_ms, prompt_tokens, completion_tokens, error)
        except Exception as exc:  # noqa: BLE001 - demo records the failure and continues
            latency_ms = (time.perf_counter() - t0) * 1000
            return ModelResult(None, "", latency_ms, estimate_tokens(prompt), 0, error=str(exc))


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
            return None
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return data if isinstance(data, dict) else None


def build_model(offline: bool):
    if offline:
        return MockModel()
    return OpenAIModel()
