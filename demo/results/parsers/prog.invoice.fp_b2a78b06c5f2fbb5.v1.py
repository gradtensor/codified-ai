"""Offline mock-codifier parser. Layout labels and fingerprints were
taken from sample invoices and recorded model outputs.
fingerprints: ['fp:b2a78b06c5f2fbb5']
labels: ['amount', 'betrag', 'bezeichnung', 'bill', 'dated', 'due', 'invoice', 'net', 'no', 'preis', 'quantity', 'rechnung', 'sales', 'tax', 'waehrung']
"""

"""Rule-based invoice extractor used by the offline mock model.

This is a stand-in for a cheap language model. It reads invoice text only.
It does not see generator ground truth.
"""


import datetime as dt
import re
from typing import Any

MONTHS = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

INVOICE_LABELS = (
    "invoice number",
    "invoice no",
    "invoice #",
    "inv no",
    "bill no",
    "document ref",
)
DATE_LABELS = ("invoice date", "bill date", "issued on", "dated", "date")
CURRENCY_LABELS = ("settlement currency", "currency", "waehrung")
SUBTOTAL_LABELS = ("subtotal", "net amount", "goods value")
TAX_LABELS = ("sales tax", "vat", "gst", "levy", "tax")
TOTAL_LABELS = ("amount due", "please pay", "total")
VENDOR_LABELS = ("supplier name", "vendor")

SKIP_TITLES = {
    "invoice",
    "tax invoice",
    "rechnung / invoice",
    "rechnung",
    "bill from",
    "goods",
    "lines:",
    "lines",
    "items:",
    "items",
    "4. items:",
}


def collapse_space_thousands(text: str) -> str:
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r"(\d) (\d{3})(?!\d)", r"\1\2", text)
    return text


def parse_amount(raw: str) -> float | None:
    s = raw.strip()
    s = re.sub(r"\b[A-Z]{3}\b", "", s)
    s = s.replace("$", "").replace("€", "").replace("£", "").strip()
    s = s.replace(" ", "")
    if not s or not re.search(r"\d", s):
        return None
    if re.search(r",\d{2}$", s) and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.search(r",\d{2}$", s) and "." not in s:
        s = s.replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def parse_date(raw: str) -> str | None:
    s = raw.strip().strip("*")
    for fmt in (
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d.%m.%Y",
        "%d-%m-%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%B %d, %Y",
        "%b %d, %Y",
    ):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    m = re.match(r"^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$", s)
    if m:
        month = MONTHS.get(m.group(2).lower())
        if month:
            try:
                return dt.date(int(m.group(3)), month, int(m.group(1))).isoformat()
            except ValueError:
                return None
    return None


def _clean_line(line: str) -> str:
    s = line.strip()
    if s.startswith("+") and set(s) <= set("+-"):
        return ""
    if s.startswith("|") and s.endswith("|"):
        inner = s.strip("|").strip()
        if set(inner) <= set("-: |"):
            return ""
        return inner
    return s


def _label_value(line: str, labels: tuple[str, ...]) -> str | None:
    cleaned = line.replace("*", "").strip()
    low = cleaned.lower()
    ordered = tuple(sorted(labels, key=len, reverse=True))
    for label in ordered:
        if low.startswith(label):
            rest = cleaned[len(label) :].lstrip(" :|/= ")
            if rest:
                return rest.strip()
        pattern = r"(?:^|[\s\|])" + re.escape(label) + r"(?:\s*[:\|/=]+\s*|\s+)(.+)$"
        m = re.search(pattern, low)
        if not m:
            continue
        idx = low.find(label)
        rest = cleaned[idx + len(label) :].lstrip(" :|/= ")
        if rest:
            return rest.strip()
    return None


def _find_labeled(lines: list[str], labels: tuple[str, ...]) -> str | None:
    for line in lines:
        found = _label_value(line, labels)
        if found:
            return found
    return None


def _line_has_label(line: str, labels: tuple[str, ...]) -> bool:
    low = line.lower().replace("*", "")
    for label in labels:
        if re.search(r"(?:^|[\s\|])" + re.escape(label) + r"(?:$|[\s:\|/=])", low):
            return True
        if low.startswith(label):
            return True
    return False


def _vendor_name(lines: list[str]) -> str | None:
    labeled = _find_labeled(lines, VENDOR_LABELS)
    if labeled:
        return labeled.split("|")[0].strip()
    for i, line in enumerate(lines):
        if line.upper().startswith("VENDOR|"):
            return line.split("|", 1)[1].strip()
        if line.lower() == "bill from" and i + 1 < len(lines):
            return lines[i + 1].strip()
        if " / " in line:
            left, right = [p.strip() for p in line.split("/", 1)]
            if re.fullmatch(r"[A-Z]{3}", right):
                return left
        if line.startswith("# "):
            return line[2:].strip()
    for line in lines:
        low = line.lower().strip()
        if not low or low in SKIP_TITLES or low.startswith("***"):
            continue
        if _line_has_label(line, INVOICE_LABELS + DATE_LABELS + CURRENCY_LABELS + SUBTOTAL_LABELS):
            continue
        if parse_date(line) or (parse_amount(line) is not None and re.fullmatch(r"[0-9A-Z., ]+", line)):
            continue
        if re.fullmatch(r"V\d{2}-\d+", line.strip()):
            continue
        if re.fullmatch(r"[A-Z]{3}", line.strip()):
            continue
        if set(line) <= set("+-|= "):
            continue
        if re.search(r"\d", line) and not re.search(r"(ltd|inc|gmbh|llc|plc)", low):
            continue
        return line.strip()
    return None


def _invoice_number(lines: list[str], text: str) -> str | None:
    labeled = _find_labeled(lines, INVOICE_LABELS)
    if labeled:
        token = re.split(r"[\s|/]", labeled.strip())[0]
        if token:
            return token
    for line in lines:
        if line.upper().startswith("INVOICE|"):
            return line.split("|", 1)[1].strip()
        if " / " in line:
            for part in line.split("/"):
                part = part.strip()
                if re.match(r"^V\d{2}-", part):
                    return part
        if re.match(r"^V\d{2}-\d+$", line.strip()):
            return line.strip()
    m = re.search(r"\bV\d{2}-\d{5}\b", text)
    return m.group(0) if m else None


def _date(lines: list[str], text: str) -> str | None:
    labeled = _find_labeled(lines, DATE_LABELS)
    if labeled:
        for token in re.split(r"[|/]", labeled):
            parsed = parse_date(token.strip())
            if parsed:
                return parsed
        parsed = parse_date(labeled)
        if parsed:
            return parsed
    for line in lines:
        if line.upper().startswith("DATE|"):
            parsed = parse_date(line.split("|", 1)[1].strip())
            if parsed:
                return parsed
        parsed = parse_date(line.strip())
        if parsed:
            return parsed
        if " / " in line:
            for part in line.split("/"):
                parsed = parse_date(part.strip())
                if parsed:
                    return parsed
    return None


def _currency(lines: list[str], text: str) -> str | None:
    labeled = _find_labeled(lines, CURRENCY_LABELS)
    if labeled:
        m = re.search(r"\b([A-Z]{3})\b", labeled)
        if m:
            return m.group(1)
    for line in lines:
        if line.upper().startswith("CURRENCY|"):
            return line.split("|", 1)[1].strip()
        if " / " in line:
            right = line.split("/")[-1].strip()
            if re.fullmatch(r"[A-Z]{3}", right):
                return right
        if re.fullmatch(r"[A-Z]{3}", line.strip()):
            return line.strip()
    m = re.search(r"\b(USD|EUR|GBP|INR|AUD)\b", text)
    return m.group(1) if m else None


def _line_items(lines: list[str]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    started = False
    for line in lines:
        low = line.lower()
        if _line_has_label(line, SUBTOTAL_LABELS + TOTAL_LABELS) or line.upper().startswith(
            ("SUBTOTAL|", "TOTAL|")
        ):
            if started or items:
                break
            continue
        if _line_has_label(line, TAX_LABELS) and (
            ":" in line or "=>" in line or " / " in line or line.upper().startswith("TAX|")
        ):
            if items:
                break
            continue

        if line.upper().startswith("ITEM|"):
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 5:
                qty, price, amount = parse_amount(parts[2]), parse_amount(parts[3]), parse_amount(parts[4])
                if None not in (qty, price, amount):
                    items.append(
                        {"description": parts[1], "qty": qty, "unit_price": price, "amount": amount}
                    )
                    started = True
            continue

        if line.count("|") >= 3:
            parts = [p.strip() for p in line.strip("|").split("|")]
            if (
                len(parts) >= 4
                and parse_amount(parts[-1]) is not None
                and parse_amount(parts[-2]) is not None
                and parse_amount(parts[1]) is not None
            ):
                items.append(
                    {
                        "description": parts[0],
                        "qty": parse_amount(parts[1]),
                        "unit_price": parse_amount(parts[-2]),
                        "amount": parse_amount(parts[-1]),
                    }
                )
                started = True
                continue
            # colon layout: "- desc | Quantity 6 | price | amount"
            if len(parts) >= 4 and parse_amount(parts[-1]) is not None and parse_amount(parts[-2]) is not None:
                qty_tokens = parts[1].split()
                qty = parse_amount(qty_tokens[-1]) if qty_tokens else None
                desc = parts[0].lstrip("-* ").strip()
                if qty is not None and desc:
                    items.append(
                        {
                            "description": desc,
                            "qty": qty,
                            "unit_price": parse_amount(parts[-2]),
                            "amount": parse_amount(parts[-1]),
                        }
                    )
                    started = True
                    continue

        m = re.match(
            r"^(?:[-*]|\d+\))\s*(.+?)\s*(?:\||;|::)\s*(?:qty|quantity|units)?\s*=?\s*([\d.,]+)\s*(?:\||;|::)\s*(?:unit=)?\s*([0-9][0-9., ]*?)\s*(?:\||;|::)\s*(?:amount=)?\s*([0-9][0-9., ]*)\s*$",
            line,
            flags=re.I,
        )
        if m:
            qty, price, amount = parse_amount(m.group(2)), parse_amount(m.group(3)), parse_amount(m.group(4))
            if None not in (qty, price, amount):
                items.append(
                    {
                        "description": m.group(1).strip(" ;|"),
                        "qty": qty,
                        "unit_price": price,
                        "amount": amount,
                    }
                )
                started = True
            continue

        m = re.match(r"^(.+?)\s+([\d.,]+)\s+x\s+(\S+)\s+=\s+(\S+)\s*$", line, flags=re.I)
        if m:
            items.append(
                {
                    "description": m.group(1).strip(),
                    "qty": parse_amount(m.group(2)),
                    "unit_price": parse_amount(m.group(3)),
                    "amount": parse_amount(m.group(4)),
                }
            )
            started = True
            continue

        if line.count(" / ") >= 3:
            parts = [p.strip() for p in line.split("/")]
            if len(parts) >= 4 and parse_amount(parts[1]) is not None and parse_amount(parts[-1]) is not None:
                items.append(
                    {
                        "description": parts[0],
                        "qty": parse_amount(parts[1]),
                        "unit_price": parse_amount(parts[2]),
                        "amount": parse_amount(parts[3]),
                    }
                )
                started = True
            continue

        tokens = line.split()
        if (
            len(tokens) >= 4
            and parse_amount(tokens[-1]) is not None
            and parse_amount(tokens[-2]) is not None
            and ":" not in line
        ):
            if parse_amount(tokens[0]) is not None and not parse_amount(tokens[1] if len(tokens) > 1 else ""):
                qty = parse_amount(tokens[0])
                desc = " ".join(tokens[1:-2])
            elif parse_amount(tokens[-3]) is not None:
                qty = parse_amount(tokens[-3])
                desc = " ".join(tokens[:-3])
            else:
                continue
            if qty is None or not desc or desc.lower() in {"description", "item", "bezeichnung"}:
                continue
            items.append(
                {
                    "description": desc,
                    "qty": qty,
                    "unit_price": parse_amount(tokens[-2]),
                    "amount": parse_amount(tokens[-1]),
                }
            )
            started = True
    return items


def _amount_for(lines: list[str], labels: tuple[str, ...], compact_key: str | None = None) -> float | None:
    if compact_key:
        for line in lines:
            if line.upper().startswith(compact_key + "|"):
                return parse_amount(line.split("|", 1)[1])
    # longer labels first so "amount due" wins over "total", and "subtotal" is not "total"
    ordered = tuple(sorted(labels, key=len, reverse=True))
    for line in lines:
        if not _line_has_label(line, ordered):
            continue
        rest = None
        if "=>" in line:
            rest = line.split("=>", 1)[1]
        elif ":" in line:
            rest = line.split(":", 1)[1]
        elif " / " in line:
            rest = line.split("/")[-1]
        else:
            nums = re.findall(r"[0-9][0-9., ]*", line)
            rest = nums[-1] if nums else None
        if rest:
            value = parse_amount(rest)
            if value is not None:
                return value
    return None


def extract_invoice(text: str) -> dict[str, Any]:
    lines = [collapse_space_thousands(_clean_line(line)) for line in text.splitlines()]
    lines = [line for line in lines if line]
    vendor = _vendor_name(lines) or ""
    invoice_number = _invoice_number(lines, text) or ""
    invoice_date = _date(lines, text) or ""
    currency = _currency(lines, text) or ""
    items = _line_items(lines)
    subtotal = _amount_for(lines, SUBTOTAL_LABELS, "SUBTOTAL")
    tax_total = _amount_for(lines, TAX_LABELS, "TAX")
    total = _amount_for(lines, TOTAL_LABELS, "TOTAL")
    if subtotal is None and items:
        subtotal = round(sum(float(i["amount"]) for i in items), 2)
    if tax_total is None:
        tax_total = 0.0
    if total is None and subtotal is not None:
        total = round(float(subtotal) + float(tax_total), 2)
    return {
        "vendor_name": vendor,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "currency": currency,
        "subtotal": subtotal if subtotal is not None else 0.0,
        "tax_total": tax_total if tax_total is not None else 0.0,
        "total": total if total is not None else 0.0,
        "line_items": items,
    }


SAMPLE_LABELS = ['amount', 'betrag', 'bezeichnung', 'bill', 'dated', 'due', 'invoice', 'net', 'no', 'preis', 'quantity', 'rechnung', 'sales', 'tax', 'waehrung']
SAMPLE_FINGERPRINTS = ['fp:b2a78b06c5f2fbb5']


def parse(text: str) -> dict:
    result = extract_invoice(text)
    if not result.get("line_items"):
        raise ValueError("layout not recognised")
    return result
