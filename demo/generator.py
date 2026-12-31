"""Synthetic multi-vendor invoice stream.

OCR is assumed already done: every invoice is plain text. Ground truth is
produced here and used only for final evaluation, never by the verifier.
"""

from __future__ import annotations

import datetime as dt
import random
from dataclasses import dataclass, field
from typing import Any

from demo.config import (
    DRIFT_VENDOR_RANKS,
    DRIFT_WEEK,
    INVOICES_PER_WEEK,
    N_VENDORS,
    N_WEEKS,
    SEED,
)

TEMPLATES = (
    "classic",
    "colon",
    "boxed",
    "european",
    "compact",
    "markdown",
    "numbered",
    "bill_from",
    "right_labels",
    "slash_header",
)

DRIFT_TEMPLATE = "drift_banner"

DATE_FORMATS = ("iso", "dmy_slash", "dmy_dot", "dmy_dash", "named", "mdy_named")
THOUSANDS = ("comma", "dot", "space", "none")
CURRENCIES = ("USD", "EUR", "GBP", "INR", "AUD")

VENDOR_STEMS = [
    "Northwind", "Contoso", "Fabrikam", "Adventure", "Wide World",
    "Litware", "Tailspin", "Graphic Design", "Blue Yonder", "Coho",
    "Alpine", "Fourth Coffee", "Lucerne", "Munson", "Trey",
    "Wingtip", "Proseware", "A. Datum", "City Power", "Consolidated",
    "Humongous", "Nod Publishers", "Margie Travel", "The Phone Co",
    "Southridge", "Woodgrove", "School of Fine Art", "Bellows",
    "Best For You", "World Wide", "Relecloud", "VanArsdel",
    "First Up", "Lamna", "Futterkiste", "Baldwin", "Museum of Design",
    "Trey Research", "Litware Labs", "Contoso Suites",
]

ITEMS = [
    "Steel bracket", "Copper fitting", "Packing crate", "Safety gloves",
    "LED panel", "Filter cartridge", "Label roll", "Cable tie pack",
    "Desk lamp", "USB hub", "Paper ream", "Toner cartridge",
    "Hose clamp", "Gasket set", "Wall mount", "Power adapter",
]


@dataclass
class Vendor:
    vendor_id: str
    name: str
    rank: int
    template: str
    date_format: str
    thousands: str
    currency: str
    tax_rate: float
    invoice_label: str
    date_label: str
    tax_label: str
    total_label: str
    subtotal_label: str
    qty_label: str
    drifted: bool = False


@dataclass
class Invoice:
    invoice_id: str
    week: int
    seq: int
    vendor_id: str
    fingerprint_layout: str
    text: str
    truth: dict[str, Any]
    source: str = "email"
    meta: dict[str, Any] = field(default_factory=dict)


def zipf_weights(n: int, s: float = 1.07) -> list[float]:
    raw = [1.0 / ((i + 1) ** s) for i in range(n)]
    total = sum(raw)
    return [w / total for w in raw]


def _vendor_name(rank: int) -> str:
    stem = VENDOR_STEMS[rank % len(VENDOR_STEMS)]
    suffix = ["Ltd", "Inc", "GmbH", "LLC", "PLC"][rank % 5]
    return f"{stem} {suffix}"


def build_vendors(rng: random.Random) -> list[Vendor]:
    vendors: list[Vendor] = []
    invoice_labels = ["Invoice Number", "Invoice No", "Inv No", "Bill No", "Invoice #"]
    date_labels = ["Invoice Date", "Date", "Bill Date", "Dated"]
    tax_labels = ["Tax", "VAT", "GST", "Sales Tax"]
    for rank in range(N_VENDORS):
        vendors.append(
            Vendor(
                vendor_id=f"V{rank:02d}",
                name=_vendor_name(rank),
                rank=rank,
                template=TEMPLATES[rank % len(TEMPLATES)],
                date_format=DATE_FORMATS[rank % len(DATE_FORMATS)],
                thousands=THOUSANDS[rank % len(THOUSANDS)],
                currency=CURRENCIES[rank % len(CURRENCIES)],
                tax_rate=[0.0, 0.05, 0.07, 0.10, 0.18, 0.20][rank % 6],
                invoice_label=invoice_labels[rank % len(invoice_labels)],
                date_label=date_labels[rank % len(date_labels)],
                tax_label=tax_labels[rank % len(tax_labels)],
                total_label="Total" if rank % 2 == 0 else "Amount Due",
                subtotal_label="Subtotal" if rank % 3 else "Net Amount",
                qty_label="Qty" if rank % 2 == 0 else "Quantity",
            )
        )
    return vendors


def apply_drift(vendors: list[Vendor]) -> None:
    for rank in DRIFT_VENDOR_RANKS:
        v = vendors[rank]
        v.drifted = True
        # Keep the vendor's label vocabulary so the family fingerprint still
        # matches, but change structure, date format and separators. The exact
        # fingerprint then falls outside the old coverage envelope.
        v.template = DRIFT_TEMPLATE
        v.date_format = "named"
        v.thousands = "space"


def format_date(day: dt.date, kind: str) -> str:
    if kind == "iso":
        return day.isoformat()
    if kind == "dmy_slash":
        return day.strftime("%d/%m/%Y")
    if kind == "dmy_dot":
        return day.strftime("%d.%m.%Y")
    if kind == "dmy_dash":
        return day.strftime("%d-%m-%Y")
    if kind == "named":
        return f"{day.day} {day.strftime('%b %Y')}"
    if kind == "mdy_named":
        return day.strftime("%B %d, %Y")
    return day.isoformat()


def format_amount(value: float, thousands: str, currency: str, with_code: bool = False) -> str:
    sign = "-" if value < 0 else ""
    value = abs(value)
    whole = int(value)
    frac = f"{value - whole:.2f}"[1:]  # .xx
    digits = str(whole)
    if thousands == "comma":
        grouped = f"{whole:,}"
        body = grouped + frac
    elif thousands == "dot":
        grouped = f"{whole:,}".replace(",", ".")
        body = grouped + frac.replace(".", ",")
    elif thousands == "space":
        grouped = f"{whole:,}".replace(",", " ")
        body = grouped + frac
    else:
        body = digits + frac
    text = sign + body
    if with_code:
        return f"{currency} {text}"
    return text


def _money(value: float) -> float:
    return round(value + 1e-9, 2)


def make_truth(rng: random.Random, vendor: Vendor, week: int, seq: int) -> dict[str, Any]:
    n_items = rng.randint(1, 5)
    line_items = []
    for _ in range(n_items):
        qty = float(rng.randint(1, 8))
        unit = _money(rng.uniform(4.5, 180.0))
        amount = _money(qty * unit)
        line_items.append(
            {
                "description": rng.choice(ITEMS),
                "qty": qty,
                "unit_price": unit,
                "amount": amount,
            }
        )
    subtotal = _money(sum(item["amount"] for item in line_items))
    tax_total = _money(subtotal * vendor.tax_rate)
    total = _money(subtotal + tax_total)
    day = dt.date(2026, 1, 5) + dt.timedelta(days=(week - 1) * 7 + rng.randint(0, 6))
    # Keep slash dates unambiguous: day is free, but we parse DMY for slash/dot/dash.
    invoice_number = f"{vendor.vendor_id}-{week:02d}{seq:03d}"
    return {
        "vendor_name": vendor.name,
        "invoice_number": invoice_number,
        "invoice_date": day.isoformat(),
        "currency": vendor.currency,
        "subtotal": subtotal,
        "tax_total": tax_total,
        "total": total,
        "line_items": line_items,
        "_date_obj": day,
    }


def render_invoice(vendor: Vendor, truth: dict[str, Any]) -> str:
    day: dt.date = truth["_date_obj"]
    date_s = format_date(day, vendor.date_format)
    amt = lambda v, code=False: format_amount(v, vendor.thousands, vendor.currency, code)
    items = truth["line_items"]
    t = vendor.template

    if t == "classic":
        lines = [
            vendor.name,
            "INVOICE",
            "",
            f"{vendor.invoice_label}: {truth['invoice_number']}",
            f"{vendor.date_label}: {date_s}",
            f"Currency: {vendor.currency}",
            "",
            f"{'Description':<20} {vendor.qty_label:>8} {'Unit Price':>12} {'Amount':>12}",
        ]
        for item in items:
            lines.append(
                f"{item['description']:<20} {item['qty']:>8.0f} {amt(item['unit_price']):>12} {amt(item['amount']):>12}"
            )
        lines += [
            "",
            f"{vendor.subtotal_label}: {amt(truth['subtotal'])}",
            f"{vendor.tax_label}: {amt(truth['tax_total'])}",
            f"{vendor.total_label}: {amt(truth['total'], True)}",
        ]
        return "\n".join(lines)

    if t == "colon":
        lines = [
            f"Vendor: {vendor.name}",
            f"{vendor.invoice_label}: {truth['invoice_number']}",
            f"{vendor.date_label}: {date_s}",
            f"Currency: {vendor.currency}",
            "Lines:",
        ]
        for item in items:
            lines.append(
                f"- {item['description']} | {vendor.qty_label} {item['qty']:.0f} | "
                f"{amt(item['unit_price'])} | {amt(item['amount'])}"
            )
        lines += [
            f"{vendor.subtotal_label}: {amt(truth['subtotal'])}",
            f"{vendor.tax_label}: {amt(truth['tax_total'])}",
            f"{vendor.total_label}: {amt(truth['total'])}",
        ]
        return "\n".join(lines)

    if t == "boxed":
        inner = [
            vendor.name,
            "TAX INVOICE",
            f"{vendor.invoice_label}: {truth['invoice_number']}",
            f"{vendor.date_label}: {date_s}",
            f"Currency: {vendor.currency}",
            f"{'Item':<20} {vendor.qty_label:>6} {'Price':>10} {'Amount':>10}",
        ]
        for item in items:
            inner.append(
                f"{item['description']:<20} {item['qty']:>6.0f} {amt(item['unit_price']):>10} {amt(item['amount']):>10}"
            )
        inner += [
            f"{vendor.subtotal_label}: {amt(truth['subtotal'])}",
            f"{vendor.tax_label}: {amt(truth['tax_total'])}",
            f"{vendor.total_label}: {amt(truth['total'])}",
        ]
        width = max(len(x) for x in inner) + 2
        bar = "+" + "-" * width + "+"
        boxed = [bar] + [f"| {row:<{width - 1}}|" for row in inner] + [bar]
        return "\n".join(boxed)

    if t == "european":
        lines = [
            vendor.name,
            "RECHNUNG / INVOICE",
            f"{vendor.invoice_label}: {truth['invoice_number']}",
            f"{vendor.date_label}: {date_s}",
            f"Waehrung: {vendor.currency}",
            f"{'Bezeichnung':<20} {vendor.qty_label:>8} {'Preis':>12} {'Betrag':>12}",
        ]
        for item in items:
            lines.append(
                f"{item['description']:<20} {item['qty']:>8.0f} {amt(item['unit_price']):>12} {amt(item['amount']):>12}"
            )
        lines += [
            f"{vendor.subtotal_label}: {amt(truth['subtotal'])}",
            f"{vendor.tax_label}: {amt(truth['tax_total'])}",
            f"{vendor.total_label}: {amt(truth['total'])}",
        ]
        return "\n".join(lines)

    if t == "compact":
        lines = [
            f"VENDOR|{vendor.name}",
            f"INVOICE|{truth['invoice_number']}",
            f"DATE|{date_s}",
            f"CURRENCY|{vendor.currency}",
        ]
        for item in items:
            lines.append(
                f"ITEM|{item['description']}|{item['qty']:.0f}|{amt(item['unit_price'])}|{amt(item['amount'])}"
            )
        lines += [
            f"SUBTOTAL|{amt(truth['subtotal'])}",
            f"TAX|{amt(truth['tax_total'])}",
            f"TOTAL|{amt(truth['total'])}",
        ]
        return "\n".join(lines)

    if t == "markdown":
        lines = [
            f"# {vendor.name}",
            "",
            f"**{vendor.invoice_label}:** {truth['invoice_number']}",
            f"**{vendor.date_label}:** {date_s}",
            f"**Currency:** {vendor.currency}",
            "",
            f"| Description | {vendor.qty_label} | Unit Price | Amount |",
            "| --- | --- | --- | --- |",
        ]
        for item in items:
            lines.append(
                f"| {item['description']} | {item['qty']:.0f} | {amt(item['unit_price'])} | {amt(item['amount'])} |"
            )
        lines += [
            "",
            f"{vendor.subtotal_label}: {amt(truth['subtotal'])}",
            f"{vendor.tax_label}: {amt(truth['tax_total'])}",
            f"{vendor.total_label}: {amt(truth['total'])}",
        ]
        return "\n".join(lines)

    if t == "numbered":
        lines = [
            vendor.name,
            f"1. {vendor.invoice_label}: {truth['invoice_number']}",
            f"2. {vendor.date_label}: {date_s}",
            f"3. Currency: {vendor.currency}",
            "4. Items:",
        ]
        for i, item in enumerate(items, start=1):
            lines.append(
                f"   {i}) {item['description']}; {vendor.qty_label}={item['qty']:.0f}; "
                f"unit={amt(item['unit_price'])}; amount={amt(item['amount'])}"
            )
        lines += [
            f"5. {vendor.subtotal_label}: {amt(truth['subtotal'])}",
            f"6. {vendor.tax_label}: {amt(truth['tax_total'])}",
            f"7. {vendor.total_label}: {amt(truth['total'])}",
        ]
        return "\n".join(lines)

    if t == "bill_from":
        lines = [
            "BILL FROM",
            vendor.name,
            f"{vendor.date_label}: {date_s}",
            f"{vendor.invoice_label}: {truth['invoice_number']}",
            f"Currency: {vendor.currency}",
            "",
            f"{vendor.qty_label:<8} {'Description':<20} {'Unit Price':>12} {'Amount':>12}",
        ]
        for item in items:
            lines.append(
                f"{item['qty']:<8.0f} {item['description']:<20} {amt(item['unit_price']):>12} {amt(item['amount']):>12}"
            )
        lines += [
            "",
            f"{vendor.subtotal_label}: {amt(truth['subtotal'])}",
            f"{vendor.tax_label}: {amt(truth['tax_total'])}",
            f"{vendor.total_label}: {amt(truth['total'])}",
        ]
        return "\n".join(lines)

    if t == "right_labels":
        lines = [
            f"{vendor.name:>40}",
            f"{'INVOICE':>40}",
            f"{truth['invoice_number']:>40}",
            f"{date_s:>40}",
            f"{vendor.currency:>40}",
            "",
        ]
        for item in items:
            lines.append(
                f"{item['description']:<20} {item['qty']:>6.0f} x {amt(item['unit_price'])} = {amt(item['amount'])}"
            )
        lines += [
            "",
            f"{vendor.subtotal_label:>24}: {amt(truth['subtotal'])}",
            f"{vendor.tax_label:>24}: {amt(truth['tax_total'])}",
            f"{vendor.total_label:>24}: {amt(truth['total'])}",
        ]
        return "\n".join(lines)

    if t == "slash_header":
        lines = [
            f"{vendor.name} / {vendor.currency}",
            f"{vendor.invoice_label} / {truth['invoice_number']} / {vendor.date_label} / {date_s}",
            "----",
        ]
        for item in items:
            lines.append(
                f"{item['description']} / {item['qty']:.0f} / {amt(item['unit_price'])} / {amt(item['amount'])}"
            )
        lines += [
            "----",
            f"{vendor.subtotal_label} / {amt(truth['subtotal'])}",
            f"{vendor.tax_label} / {amt(truth['tax_total'])}",
            f"{vendor.total_label} / {amt(truth['total'])}",
        ]
        return "\n".join(lines)

    # drift_banner: same label vocabulary, new structure and separators
    lines = [
        "*** REVISED BILLING FORMAT ***",
        vendor.name,
        f"{vendor.date_label}: {date_s}",
        f"{vendor.invoice_label}: {truth['invoice_number']}",
        f"Currency: {vendor.currency}",
        "Lines:",
    ]
    for item in items:
        lines.append(
            f"* {item['description']} :: {vendor.qty_label} {item['qty']:.0f} :: "
            f"{amt(item['unit_price'])} :: {amt(item['amount'])}"
        )
    lines += [
        f"{vendor.subtotal_label} => {amt(truth['subtotal'])}",
        f"{vendor.tax_label} => {amt(truth['tax_total'])}",
        f"{vendor.total_label} => {amt(truth['total'])}",
    ]
    return "\n".join(lines)


def public_truth(truth: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in truth.items() if not k.startswith("_")}


def generate_stream(seed: int = SEED) -> tuple[list[Vendor], list[Invoice]]:
    rng = random.Random(seed)
    vendors = build_vendors(rng)
    weights = zipf_weights(N_VENDORS)
    stream: list[Invoice] = []
    seq = 0
    for week in range(1, N_WEEKS + 1):
        if week == DRIFT_WEEK:
            apply_drift(vendors)
        for _ in range(INVOICES_PER_WEEK):
            seq += 1
            vendor = rng.choices(vendors, weights=weights, k=1)[0]
            truth_full = make_truth(rng, vendor, week, seq)
            text = render_invoice(vendor, truth_full)
            stream.append(
                Invoice(
                    invoice_id=f"INV-{seq:05d}",
                    week=week,
                    seq=seq,
                    vendor_id=vendor.vendor_id,
                    fingerprint_layout=vendor.template,
                    text=text,
                    truth=public_truth(truth_full),
                    meta={
                        "vendor_rank": vendor.rank,
                        "drifted": vendor.drifted,
                        "template": vendor.template,
                    },
                )
            )
    return vendors, stream
