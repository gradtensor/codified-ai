"""Codifier: write a pure-Python parser for one layout.

Real mode asks the configured chat model to write parse(text).
Offline mode uses a deterministic stand-in: it inspects sample inputs and
recorded outputs, then emits a self-contained parser. That stand-in is not
a language model. It is labelled as such in the README.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from demo.fingerprint import fingerprint, label_tokens
from demo.model import MockModel


CODIFY_PROMPT = """Write a pure Python parser for one invoice layout.

The function must be:

    def parse(text: str) -> dict:

Return keys: vendor_name, invoice_number, invoice_date (YYYY-MM-DD), currency,
subtotal, tax_total, total, line_items (list of dicts with description, qty,
unit_price, amount).

Use only the Python standard library modules re, json, math, datetime, decimal.
Do not read files or use the network.

Match the recorded outputs on the samples below. Samples:

"""


def _extract_source() -> str:
    return Path(__file__).with_name("extract.py").read_text(encoding="utf-8")


def synthesize_offline_parser(samples: list[dict[str, Any]]) -> str:
    """Deterministic offline stand-in for a model writing a parser."""
    labels = sorted({tok for sample in samples for tok in label_tokens(sample["input_text"])})
    fps = sorted({fingerprint(sample["input_text"]) for sample in samples})
    header = (
        '"""Offline mock-codifier parser. Layout labels and fingerprints were\n'
        "taken from sample invoices and recorded model outputs.\n"
        f"fingerprints: {fps}\n"
        f"labels: {labels}\n"
        '"""\n\n'
    )
    # extract.py already imports the stdlib modules the sandbox allows.
    body = _extract_source().replace("from __future__ import annotations\n", "")
    footer = f"""

SAMPLE_LABELS = {labels!r}
SAMPLE_FINGERPRINTS = {fps!r}


def parse(text: str) -> dict:
    result = extract_invoice(text)
    if not result.get("line_items"):
        raise ValueError("layout not recognised")
    return result
"""
    return header + body + footer


def strip_code_fence(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines)
    return text.strip() + "\n"


def codify(model, samples: list[dict[str, Any]]) -> tuple[str, dict[str, Any]]:
    meta = {"codifier": "offline-synthesizer" if isinstance(model, MockModel) else getattr(model, "name", "model")}
    if isinstance(model, MockModel):
        source = synthesize_offline_parser(samples)
        meta["prompt_tokens"] = 0
        meta["completion_tokens"] = 0
        meta["latency_ms"] = 0.0
        return source, meta
    chunks = [CODIFY_PROMPT]
    for i, sample in enumerate(samples, start=1):
        chunks.append(f"--- sample {i} input ---\n{sample['input_text']}\n")
        chunks.append(f"--- sample {i} recorded output ---\n{sample['model_output']}\n")
    prompt = "\n".join(chunks)
    result = model.complete(prompt)
    meta["prompt_tokens"] = result.prompt_tokens
    meta["completion_tokens"] = result.completion_tokens
    meta["latency_ms"] = result.latency_ms
    meta["error"] = result.error
    source = strip_code_fence(result.raw)
    return source, meta
