# Codified AI specification, draft v0.1

> **Draft. Open for comment.** This is a starting point for discussion, not a finished standard. Field names, formats and rules will change. To propose a change, open an issue or a pull request against this file. See [CONTRIBUTING.md](CONTRIBUTING.md).

This draft defines the core formats a Codified AI system needs so that different implementations can describe, verify and exchange codified programs in the same way:

1. [Task contract](#1-task-contract)
2. [Coverage envelope](#2-coverage-envelope)
3. [Verification record](#3-verification-record)
4. [Promotion and demotion rules](#4-promotion-and-demotion-rules)
5. [Codification rate](#5-codification-rate)

Examples are written in YAML. JSON is equivalent. The examples are illustrative and use placeholder identifiers.

## Conventions

- `id` fields are stable strings chosen by the implementer.
- Timestamps are RFC 3339 in UTC.
- Hashes are written as `sha256:<hex>`.
- A **trace** is one recorded model call or agent run: input, output, tool calls, and metadata such as time and source.

## 1. Task contract

A task contract declares what a task takes in, what it must return, and the rules that must always hold. It is what makes the engine domain-agnostic: the platform only needs to check whether a codified program honours the contract, and whether its outputs match what the model produced on the same inputs.

| Field | Required | Meaning |
| --- | --- | --- |
| `contract_id` | yes | Stable identifier for the task. |
| `version` | yes | Contract version. A change to schemas or invariants bumps the version and invalidates verification records made against the old one. |
| `description` | no | Plain-language description of the task. |
| `input_schema` | yes | JSON Schema for the task input. |
| `output_schema` | yes | JSON Schema for the task output. |
| `invariants` | yes | Rules that every valid output must satisfy, optionally relative to the input. Each has an `id`, a `description`, and a `check`. |
| `side_effects` | no | Actions the task is allowed to perform, for agent tasks. Anything not listed is not allowed. |
| `fingerprint_hints` | no | Fields or features suggested for grouping inputs by shape. Hints only; see open problem 1. |

An invariant `check` names how the rule is evaluated. Draft options: `expression` (a small, side-effect-free expression language, to be chosen), or `validator` (a reference to a sandboxed function supplied with the contract).

### Example: multi-vendor invoice extraction

```yaml
contract_id: finance.invoice_extraction
version: 1
description: Extract structured fields from supplier invoices that arrive in many vendor formats.
input_schema:
  type: object
  required: [document, source]
  properties:
    document:
      type: object
      description: The invoice, as text, or as an image or PDF reference read by OCR.
      properties:
        media_type: { type: string }
        text: { type: string }
        file_ref: { type: string }
    source:
      type: string
      description: Channel the invoice arrived through, for example email or upload.
output_schema:
  type: object
  required: [vendor_name, invoice_number, currency, line_items, subtotal, tax_total, total]
  properties:
    vendor_name: { type: string }
    vendor_gstin: { type: [string, "null"] }
    invoice_number: { type: string }
    invoice_date: { type: string, format: date }
    currency: { type: string }
    line_items:
      type: array
      items:
        type: object
        required: [description, quantity, unit_price, amount]
        properties:
          description: { type: string }
          quantity: { type: number }
          unit_price: { type: number }
          tax_rate: { type: number }
          amount: { type: number }
    subtotal: { type: number }
    tax_total: { type: number }
    total: { type: number }
invariants:
  - id: line_items_sum_to_subtotal
    description: Line items sum to the subtotal.
    check:
      expression: "abs(sum(output.line_items[*].amount) - output.subtotal) <= 0.01"
  - id: subtotal_plus_tax_is_total
    description: Subtotal plus tax equals the total.
    check:
      expression: "abs(output.subtotal + output.tax_total - output.total) <= 0.01"
  - id: tax_matches_rate
    description: Tax matches the rate applied to the taxable value.
    check:
      validator: "validators/tax_matches_rate"
  - id: gstin_format
    description: If a GST number is present, it has the valid GSTIN format.
    check:
      expression: "output.vendor_gstin == null or matches(output.vendor_gstin, gstin_pattern)"
fingerprint_hints: [document.media_type, source, layout]
```

All vendors share this one contract. Each high-volume vendor layout can get its own codified program, with its own coverage envelope, once it is proven.

### Example: new-hire onboarding agent

```yaml
contract_id: it.onboarding_new_hire
version: 1
description: Set up accounts, access and equipment for a new hire.
input_schema:
  type: object
  required: [employee, role, department, start_date]
  properties:
    employee:
      type: object
      required: [full_name, employee_id]
      properties:
        full_name: { type: string }
        employee_id: { type: string }
        manager_id: { type: string }
    role: { type: string }
    department: { type: string }
    location: { type: string }
    start_date: { type: string, format: date }
    employment_type: { type: string, enum: [full_time, contractor, intern] }
output_schema:
  type: object
  required: [steps, status]
  properties:
    steps:
      type: array
      description: The actions taken or planned, in order.
      items:
        type: object
        required: [action, target, result]
        properties:
          action: { type: string }
          target: { type: string }
          parameters: { type: object }
          result: { type: string, enum: [planned, done, failed, skipped] }
    status: { type: string, enum: [completed, partial, failed] }
side_effects:
  - action: create_email_account
  - action: add_to_slack_channel
  - action: order_laptop
  - action: grant_repo_access
invariants:
  - id: only_allowed_actions
    description: Every step is one of the allowed side effects.
    check:
      expression: "all(step.action in contract.side_effects for step in output.steps)"
  - id: access_matches_role
    description: Repo and channel access granted is within what the role and department allow.
    check:
      validator: "validators/access_policy"
  - id: no_duplicate_grants
    description: No permission is granted twice in one run.
    check:
      expression: "unique(output.steps, key=[action, target])"
  - id: required_steps_present
    description: A completed run includes the email account step.
    check:
      expression: "output.status != 'completed' or any(step.action == 'create_email_account' for step in output.steps)"
fingerprint_hints: [role, department, location, employment_type]
```

## 2. Coverage envelope

A coverage envelope states exactly which input shapes a codified program has been proven on. The router sends a request to a codified program only if the request's shape is inside its envelope. Everything else goes to the model.

| Field | Required | Meaning |
| --- | --- | --- |
| `envelope_id` | yes | Identifier. |
| `program_id`, `program_version` | yes | The program this envelope belongs to. |
| `contract_id`, `contract_version` | yes | The contract the program implements. |
| `shapes` | yes | The input shapes covered. How a shape is described is open (open problem 1). Draft options include fingerprint values, schema constraints, and references to clusters of traces. |
| `exclusions` | no | Shapes explicitly excluded, for example known edge cases that failed verification. |
| `evidence` | yes | References to the traces or datasets the envelope was derived from, with counts. |
| `out_of_envelope_policy` | yes | What happens to an input outside the envelope. Draft default: `fallback_to_model`. |
| `verification_record` | yes | The verification record that supports this envelope. |

```yaml
envelope_id: env.invoice.vendor_a.v3
program_id: prog.invoice.vendor_a
program_version: 3
contract_id: finance.invoice_extraction
contract_version: 1
shapes:
  - kind: fingerprint
    fingerprint_version: fp-0.1
    values: ["layout:vendor_a:v2", "layout:vendor_a:v3"]
  - kind: schema_constraint
    description: Text-layer PDFs only; scanned images are excluded.
    constraint: "input.document.media_type == 'application/pdf' and has_text_layer(input.document)"
exclusions:
  - kind: description
    description: Vendor A credit notes, which use a different layout.
evidence:
  trace_refs: ["traces/finance/2026-10/*.jsonl"]
  trace_count: 0   # fill in from the real sample
out_of_envelope_policy: fallback_to_model
verification_record: vr.prog.invoice.vendor_a.v3
```

The `trace_count` above is a placeholder, not a measured value.

## 3. Verification record

A verification record is the signed evidence behind a promotion. It records what was tested, against which data, against which oracle, at which pass mark, and with what result.

| Field | Required | Meaning |
| --- | --- | --- |
| `record_id` | yes | Identifier. |
| `program_id`, `program_version` | yes | The candidate program and its version. |
| `program_hash` | yes | Hash of the program artifact, so the record cannot be reused for different code. |
| `ladder_rung` | yes | One of `cached_answer`, `template_rules`, `small_frozen_model`, `pure_code`. |
| `contract_id`, `contract_version` | yes | The contract verified against. |
| `oracle` | yes | The test oracle: the model whose recorded outputs the program is checked against, with model name, version and configuration. |
| `datasets` | yes | Trace sample and dataset references used, each with a hash, a count, and its role (`verification`, `edge_cases`, `shadow`, `canary`). Verification data should be separate from the data used to write the program. |
| `pass_mark` | yes | The bar, fixed before the run: the parity metric, the minimum value, the maximum allowed invariant violation rate, and when it was fixed. |
| `results` | yes | Measured values for each metric, invariant violations, fallback triggers observed, and the outcome (`pass` or `fail`). |
| `coverage_envelope` | yes | The envelope this record supports. |
| `created_at` | yes | When the verification ran. |
| `signature` | yes | Signature over the canonical record, with the signing key identifier and algorithm. |

```yaml
record_id: vr.prog.invoice.vendor_a.v3
program_id: prog.invoice.vendor_a
program_version: 3
program_hash: "sha256:<program artifact hash>"
ladder_rung: pure_code
contract_id: finance.invoice_extraction
contract_version: 1
oracle:
  kind: recorded_model_output
  model: "<oracle model name>"
  model_version: "<version>"
  config_hash: "sha256:<oracle config hash>"
datasets:
  - ref: "traces/finance/vendor_a/holdout.jsonl"
    hash: "sha256:<dataset hash>"
    count: 0   # placeholder
    role: verification
  - ref: "generated/vendor_a/edge_cases.jsonl"
    hash: "sha256:<dataset hash>"
    count: 0   # placeholder
    role: edge_cases
pass_mark:
  fixed_at: "2026-12-01T00:00:00Z"
  parity_metric: field_level_match
  min_parity: null          # set per task before the run
  max_invariant_violation_rate: 0
results:
  parity: null              # measured
  invariant_violations: null
  outcome: null             # pass or fail
coverage_envelope: env.invoice.vendor_a.v3
created_at: "2026-12-02T00:00:00Z"
signature:
  algorithm: "<for example ed25519>"
  key_id: "<signing key id>"
  value: "<signature over canonical record>"
```

Null values are placeholders to be filled by an implementation. The pass mark must be recorded with a `fixed_at` earlier than the verification run.

## 4. Promotion and demotion rules

### Promotion

A candidate program may be promoted to serve traffic only if all of the following hold:

1. **Contract.** It declares the contract and version it implements, and its outputs conform to the output schema.
2. **Pass mark fixed first.** A pass mark was recorded before verification ran.
3. **Verification passed.** On held-out traces and generated edge cases, parity with the oracle meets the pass mark, and invariant violations are within the allowed rate.
4. **Envelope defined.** A coverage envelope exists and is supported by the verification record.
5. **Signed record.** A signed verification record exists and matches the program hash.
6. **Shadow mode.** It ran alongside the model without serving its output, and stayed within the pass mark.
7. **Canary.** It served a small share of in-envelope traffic, and stayed within the pass mark with no unexplained fallbacks.

Each stage is recorded. A failure at any stage sends the candidate back to the codifier or leaves the cluster on the model.

### Runtime guard

For every request served by a codified program:

- If the input is outside the program's coverage envelope, route it to the model.
- If the program's output fails the output schema or any invariant, or the program signals it cannot handle the input, send the request to the model and record why.
- The caller always gets a normal answer.

### Demotion

A promoted program is demoted, and its traffic returns to the model, when any of the following holds over a monitoring window:

- Its guard failure or fallback rate rises above a demotion threshold set in advance.
- Its outputs on shadowed or sampled requests stop matching the oracle within the pass mark.
- The drift monitor detects distribution shift: the kinds of inputs arriving differ from those the program was proven on.
- Its contract version changes.

A demoted program keeps its history in the registry. Its cluster goes back to the pattern miner, and a new version must earn promotion again through the full promotion path. Thresholds and window sizes are per task and are an open design question.

## 5. Codification rate

The **codification rate** is the share of requests served by codified programs that have earned their place.

For a time window, task, or input shape:

```
codification_rate = served_by_codified / total_requests
```

- `total_requests`: all requests for the task in the window.
- `served_by_codified`: requests whose final answer came from a promoted codified program, inside its coverage envelope, that passed the runtime guard.
- Requests that were routed to a codified program but fell back to the model count as served by the model.
- Requests served by a program that is in shadow mode or has been demoted count as served by the model.
- Every rung of the ladder counts, including cached answers and small frozen models, as long as the program was promoted through verification.

Report it together with:

- **Fallback rate:** requests sent to a codified program that fell back to the model, divided by requests sent to a codified program.
- **Parity:** agreement between codified outputs and the oracle on checked requests.
- **Guard escapes:** codified outputs that were wrong but not caught by the guard, measured on audited samples. This is the number that decides whether the worst case really is today's behaviour.

Report per task and per input shape, not only as one overall number.

## Open questions for this draft

- Which expression language should invariants use?
- How should input shapes be described in a coverage envelope across documents, JSON, chat messages and tool calls?
- What parity metrics are right for semi-structured and free-text outputs?
- How should canonical form and signing be defined so records can be verified across implementations?
- Should shadow and canary results be part of the same verification record or separate records?

See [docs/open-problems.md](docs/open-problems.md).
