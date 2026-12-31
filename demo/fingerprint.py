"""Layout fingerprint for plain-text invoices.

Method (documented for the demo README):

1. Split the document into lines and classify each line by structure, not by
   the field values on it. Classes include blank, banner, label-value,
   table header, line item, separator, and title.
2. Collapse runs of line-item rows to a single LINE_ITEM+ token so invoice
   length does not change the fingerprint.
3. Collect label tokens only from non-item lines: alphabetic words in a
   label position (before ':', '|', '/', or '=>'), markdown labels, and
   header words such as Qty or Description. Invoice numbers, amounts, dates
   and item descriptions are not labels.
4. Record field order: the order in which invoice number, date, currency,
   line items, subtotal, tax and total first appear, using label cues on
   non-item lines.
5. Hash the tuple (collapsed line structure, sorted label tokens, field
   order). That hash is the exact fingerprint used for grouping and for
   the coverage envelope.

A coarser family fingerprint hashes only the sorted label tokens. The
router uses the family key to notice that a request looks related to a
promoted program, then checks the exact fingerprint against the envelope.
A layout change that keeps the same labels but changes structure therefore
shows up as an envelope miss.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

LABEL_SPLIT = re.compile(r"[:|]|=>| / ")
WORD = re.compile(r"[A-Za-z][A-Za-z0-9#]*")
AMOUNTISH = re.compile(r"\d")
SEPARATOR = re.compile(r"^[\s+\-=|*_]+$")

HEADER_WORDS = {
    "invoice",
    "tax",
    "rechnung",
    "bill",
    "from",
    "description",
    "qty",
    "quantity",
    "units",
    "amount",
    "price",
    "item",
    "goods",
    "lines",
    "items",
    "bezeichnung",
    "preis",
    "betrag",
    "vendor",
    "supplier",
    "currency",
    "waehrung",
    "subtotal",
    "total",
}

FIELD_CUES = (
    ("invoice_number", ("invoice", "inv no", "bill no", "document ref", "invoice #")),
    ("invoice_date", ("date", "dated", "issued on", "datum")),
    ("currency", ("currency", "waehrung", "settlement currency")),
    ("line_items", ("description", "qty", "quantity", "units", "goods", "lines", "items", "bezeichnung")),
    ("subtotal", ("subtotal", "net amount", "goods value")),
    ("tax", ("sales tax", "tax", "vat", "gst", "levy")),
    ("total", ("amount due", "please pay", "total")),
)


def _strip_box(line: str) -> str:
    s = line.strip()
    if s.startswith("|") and s.endswith("|") and s.count("|") >= 2:
        inner = s.strip("|").strip()
        if set(inner) <= set("-: |"):
            return "---"
        return inner
    if s.startswith("|") and s.endswith("|"):
        return s.strip("|").strip()
    return s


def classify_line(line: str) -> str:
    raw = line.rstrip()
    if not raw.strip():
        return "BLANK"
    s = _strip_box(raw)
    if not s:
        return "BLANK"
    if s.startswith("***"):
        return "BANNER"
    if SEPARATOR.match(s) or s in {"----", "---"}:
        return "SEPARATOR"
    low = s.lower()
    headerish = any(
        tok in low
        for tok in ("description", "qty", "quantity", "unit price", "bezeichnung", "units")
    )
    has_money = bool(re.search(r"\d+[.,]\d{2}", s))
    if headerish and not has_money and ":" not in s and not s.startswith("- "):
        return "TABLE_HEADER"
    if s.upper().startswith("ITEM|"):
        return "LINE_ITEM"
    if raw.strip().startswith("|") and AMOUNTISH.search(s) and "---" not in s:
        return "LINE_ITEM"
    if (s.startswith("- ") or s.startswith("* ") or re.match(r"^\d+\)", s)) and AMOUNTISH.search(s):
        return "LINE_ITEM"
    if " x " in low and " = " in s and AMOUNTISH.search(s):
        return "LINE_ITEM"
    if s.count(" / ") >= 3 and AMOUNTISH.search(s):
        return "LINE_ITEM"
    if s.count(" :: ") >= 3:
        return "LINE_ITEM"
    tokens = s.split()
    if (
        len(tokens) >= 4
        and AMOUNTISH.search(tokens[-1])
        and AMOUNTISH.search(tokens[-2])
        and ":" not in s
        and "=>" not in s
    ):
        return "LINE_ITEM"
    if re.match(r"^\d+(\.\d+)?\s+\S+", s) and len(tokens) >= 4:
        return "LINE_ITEM"
    if LABEL_SPLIT.search(s) or s.lower().startswith("**") or s.upper().startswith(
        ("VENDOR|", "INVOICE|", "DATE|", "CURRENCY|", "SUBTOTAL|", "TAX|", "TOTAL|")
    ):
        return "LABEL_VALUE"
    return "TITLE"


def collapse_structure(classes: list[str]) -> list[str]:
    out: list[str] = []
    for cls in classes:
        if cls == "BLANK":
            if out and out[-1] == "BLANK":
                continue
            out.append("BLANK")
            continue
        if cls == "LINE_ITEM":
            if out and out[-1] == "LINE_ITEM+":
                continue
            out.append("LINE_ITEM+")
            continue
        out.append(cls)
    while out and out[0] == "BLANK":
        out.pop(0)
    while out and out[-1] == "BLANK":
        out.pop()
    return out


def _is_item_or_noise(cls: str) -> bool:
    return cls in {"LINE_ITEM", "BLANK", "SEPARATOR"}


def label_tokens(text: str) -> list[str]:
    tokens: set[str] = set()
    for line in text.splitlines():
        cls = classify_line(line)
        if _is_item_or_noise(cls):
            continue
        s = _strip_box(line)
        if not s:
            continue
        if cls != "BANNER" and (LABEL_SPLIT.search(s) or s.startswith("**")):
            left = LABEL_SPLIT.split(s.replace("*", " "), maxsplit=1)[0]
            for word in WORD.findall(left):
                if not AMOUNTISH.search(word):
                    tokens.add(word.lower())
        if cls in {"TABLE_HEADER", "TITLE", "LABEL_VALUE"} and cls != "BANNER":
            for word in WORD.findall(s.replace("*", " ")):
                if word.lower() in HEADER_WORDS:
                    tokens.add(word.lower())
        if s.startswith("#"):
            tokens.add("title")
    return sorted(tokens)


def field_order(text: str) -> list[str]:
    seen: list[str] = []
    for line in text.splitlines():
        cls = classify_line(line)
        if cls == "LINE_ITEM":
            if "line_items" not in seen:
                seen.append("line_items")
            continue
        if _is_item_or_noise(cls):
            continue
        low = _strip_box(line).lower()
        for field, cues in FIELD_CUES:
            if field in seen:
                continue
            if any(cue in low for cue in cues):
                seen.append(field)
        if cls == "TABLE_HEADER" and "line_items" not in seen:
            seen.append("line_items")
    return seen


def fingerprint_parts(text: str) -> dict[str, Any]:
    classes = [classify_line(line) for line in text.splitlines()]
    structure = collapse_structure(classes)
    labels = label_tokens(text)
    order = field_order(text)
    return {"structure": structure, "labels": labels, "field_order": order}


def _hash(payload: Any) -> str:
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


def fingerprint(text: str) -> str:
    return "fp:" + _hash(fingerprint_parts(text))


def family_fingerprint(text: str) -> str:
    return "fam:" + _hash({"labels": label_tokens(text)})
