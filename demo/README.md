# Codified AI reference demo

This is a toy reference demo of the Codified AI loop on one task: multi-vendor invoice extraction. It is not a production implementation.

The committed results in `demo/results/` were produced in **offline mode** with a deterministic mock model. No API key was available in the environment that generated them. See `demo/results/MODE.txt`.

## What it shows

Every invoice goes through a gateway.

1. The fingerprinter turns the plain-text invoice into a layout signature.
2. The router sends the request to a promoted program only if the fingerprint is inside that program's coverage envelope.
3. The runtime guard checks the program output against the task contract and invariants. On failure, the request falls back to the model at once.
4. Otherwise the model extracts the fields. The call is recorded as a trace.
5. In the background, once per simulated week, the pattern miner groups traces by fingerprint. High-volume groups go to the codifier, then the verifier.
6. The verifier runs the candidate parser in a restricted subprocess and compares it to the model's recorded outputs. The pass mark is fixed in `demo/config.py` before any run: 99% field-level parity and zero invariant violations. Ground truth from the generator is not used as the oracle.
7. A pass is followed by a shadow check on further held-out traces, then promotion. A signed verification record is written.
8. The drift monitor demotes a program when guard failures or close envelope misses rise, or when a program that was serving traffic suddenly matches nothing. Demoted traffic returns to the model and can be re-codified later.

The headline metric is the **codification rate**: the share of invoices whose final answer came from a promoted program that passed the guard.

## Task

OCR is assumed already done. Each invoice is plain text.

The contract asks for `vendor_name`, `invoice_number`, `invoice_date` (ISO), `currency`, `subtotal`, `tax_total`, `total`, and `line_items[]` with `description`, `qty`, `unit_price` and `amount`.

Invariants include:

- line amounts sum to the subtotal within 0.01
- subtotal plus tax equals the total within 0.01
- the date is a real ISO calendar date
- each line amount equals quantity times unit price within 0.01

## Data

A synthetic generator builds 40 vendors with a Zipf-like volume distribution, 10 layout templates, per-vendor label and format quirks, and noise such as varied date formats and thousands separators. The stream is 12 weeks of 200 invoices (2,400 total). Around week 8, the two highest-volume vendors change layout.

Ground truth comes from the generator and is used only for final evaluation.

## Fingerprint method

The fingerprinter ignores field values and looks at layout:

- classify each line (title, label-value, table header, line item, banner, separator)
- collapse runs of line items so invoice length does not change the signature
- collect label tokens from non-item lines
- record the order in which invoice number, date, currency, lines and totals appear
- hash that tuple

A coarser family match uses label-token overlap. If a request looks related to a promoted program but the exact fingerprint is outside the envelope, the router falls back to the model.

## How to run

Python 3.11 is the intended runtime.

```bash
python3.11 -m pip install -r demo/requirements.txt
python3.11 -m demo.run --offline
python3.11 -m unittest discover -s demo/tests -v
```

Or:

```bash
make demo
make test
```

Offline mode needs no API key. Real mode uses an OpenAI-compatible chat API:

```bash
export OPENAI_API_KEY=...
export OPENAI_BASE_URL=https://api.openai.com/v1   # optional
export MODEL=gpt-4o-mini                          # optional
python3.11 -m demo.run
```

## Outputs

| Path | What it is |
| --- | --- |
| `demo/results/metrics.csv` | Per-week codification rate, model calls, estimated token cost, latency, accuracy, demotions |
| `demo/results/codification_rate.png` | Codification rate and model calls over the 12 weeks |
| `demo/results/demo.gif` | Phone-readable weekly progression, about 20 seconds |
| `demo/results/records/` | Signed verification records |
| `demo/results/parsers/` | Generated parsers |
| `demo/results/summary.json` | Headline numbers from the run |
| `demo/results/MODE.txt` | Which mode produced the committed results |

Token cost is an estimate from character counts and a placeholder cheap-model rate. It is not a measured bill.

## What is simplified

- One task, synthetic invoices, OCR assumed done.
- Offline mode uses a rule-based extractor as the mock model, with deterministic injected errors on about 1.5% of invoices. The offline codifier is a deterministic stand-in that writes a parser from sample inputs and recorded outputs. It is not a language model.
- Shadow mode is a held-out replay in the weekly background step, not a long live shadow period. There is no separate canary slice.
- The sandbox is a restricted subprocess with a short import allow-list. It is not a production security boundary.
- Verification records are signed with a local demo HMAC key, not a production signing key.
- Canary, multi-tenant isolation, and a persistent trace store are out of scope.

## Limitations

This demo can show the shape of earned determinism on a toy stream. It cannot show production accuracy, production cost, or that the same loop works on real vendor PDFs. The mock model's errors are injected, not sampled from a live model. Real-mode results will differ if someone reruns with an API key.
