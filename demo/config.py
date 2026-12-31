"""Demo configuration. Pass marks and demotion thresholds are fixed here before any run."""

from __future__ import annotations

# Task
CONTRACT_ID = "finance.invoice_extraction"
CONTRACT_VERSION = 1

# Stream
SEED = 20261231
N_VENDORS = 40
N_WEEKS = 12
INVOICES_PER_WEEK = 200
DRIFT_WEEK = 8  # 1-indexed; layout change starts this week
DRIFT_VENDOR_RANKS = (0, 1)  # two highest-volume vendors

# Pattern miner
VOLUME_THRESHOLD = 18
CODIFY_SAMPLE_SIZE = 6
VERIFY_HOLDOUT_SIZE = 10
SHADOW_SIZE = 8

# Pass mark, fixed before any run (SPEC: recorded with fixed_at earlier than verification)
PASS_MARK_FIXED_AT = "2026-12-01T00:00:00Z"
MIN_FIELD_PARITY = 0.99
MAX_INVARIANT_VIOLATION_RATE = 0.0

# Runtime / drift
DEMOTION_WINDOW = 20  # recent in-family requests per program
DEMOTION_FAILURE_RATE = 0.25  # guard failures or envelope misses
DEMOTION_MIN_EVENTS = 6

# Mock model
MOCK_ERROR_RATE = 0.015  # invoice-level injection; typically one field

# Cost model (estimates only; labelled as such in outputs)
CHARS_PER_TOKEN = 4.0
USD_PER_MILLION_TOKENS = 0.15  # placeholder cheap-model rate, not a measured bill

# Signing (local demo key, not a production secret)
DEMO_HMAC_KEY = b"codified-ai-demo-local-key-not-for-production"
DEMO_HMAC_KEY_ID = "demo-local-hmac-v1"

# Model defaults
DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_BASE_URL = "https://api.openai.com/v1"

# Sandbox
PARSER_TIMEOUT_SEC = 2.0
