# Open problems

These are the questions I think decide whether Codified AI works in production. I do not have settled answers. Each one has an issue where you can comment with your approach.

| # | Problem | Issue |
| --- | --- | --- |
| 1 | **Generic input-shape fingerprints.** How do we describe the shape of an input across documents, JSON, chat messages and tool calls, without hand-building features for each domain? | [Open problem 1: Generic input-shape fingerprints](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+%22Open%20problem%201%3A%20Generic%20input-shape%20fingerprints%22) |
| 2 | **Equivalence for semi-structured and free-text outputs.** Exact match works for structured fields. What is the right parity test when the output is a summary, a classification with reasons, or a drafted reply? | [Open problem 2: Equivalence for semi-structured and free-text outputs](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+%22Open%20problem%202%3A%20Equivalence%20for%20semi-structured%20and%20free-text%20outputs%22) |
| 3 | **Coverage envelopes and unfamiliar inputs.** How should a program state which inputs it is allowed to handle, and how do we detect new inputs that fall outside that range? | [Open problem 3: Coverage envelopes and unfamiliar inputs](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+%22Open%20problem%203%3A%20Coverage%20envelopes%20and%20unfamiliar%20inputs%22) |
| 4 | **Where to stop on the ladder.** When is a small fine-tuned model the right endpoint, and when is pure code better? | [Open problem 4: Where to stop on the ladder](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+%22Open%20problem%204%3A%20Where%20to%20stop%20on%20the%20ladder%22) |
| 5 | **Security of generated code.** How do we sandbox codified programs, restrict what they can access, and check them for unsafe behaviour before promotion? | [Open problem 5: Security of generated code](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+%22Open%20problem%205%3A%20Security%20of%20generated%20code%22) |
| 6 | **Maintainability.** Hundreds of codified programs will accumulate. How do we keep them understandable, versioned, and easy to retire? | [Open problem 6: Maintainability](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+%22Open%20problem%206%3A%20Maintainability%22) |
| 7 | **Benchmarks for codification rate.** What public workloads and scoring rules would let different approaches compare codification rate, parity and fallback safety fairly? | [Open problem 7: Benchmarks for codification rate](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+%22Open%20problem%207%3A%20Benchmarks%20for%20codification%20rate%22) |

## Also open

- [Working group: sign up](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+%22Working+group%3A+sign+up%22). The fortnightly working group starts once at least 6 to 8 people commit to joining.
- Issues labelled [`good first issue`](https://github.com/gradtensor/codified-ai/issues?q=is%3Aissue+label%3A%22good+first+issue%22).

Everyone who helps crack one of these problems will be credited in the next write-up. See [CONTRIBUTING.md](../CONTRIBUTING.md#credit).
