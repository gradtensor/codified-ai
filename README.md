# Codified AI

**Codified AI is AI that turns its own repeated work into verified code.**

Run on the model until the pattern is proven, then codify it.

> **Status:** early draft spec. There is no production implementation yet. A toy reference demo now exists under [demo/](demo/). I am looking for collaborators. Everything here is open for comment.

Article: [X Article link coming 5 Jan 2027]

## The problem

Picture an onboarding agent that gets the same request 200 times a month: set up a new hire. Every time, it reasons from scratch through the same 14 steps: create the email account, add them to the right Slack channels, provision their laptop, grant repo access. Every run costs tokens and takes minutes, and every now and then it takes a slightly different path.

Most production AI re-solves problems it has already solved, and pays full price every time. The cost is not only tokens. It is also latency, answers that drift between identical requests, and audit effort.

A second example: a finance team receives invoices from hundreds of vendors, each in its own format. High-volume vendor formats can be learned and codified one by one. The long tail of rare or new vendors stays on the model.

## Earned determinism

**In Codified AI, determinism is earned.** A path only becomes code after it passes verification at a fixed pass mark, checked against the model's recorded output as the test oracle. It goes back to the model the moment it drifts.

Generating code for a repeated pattern is no longer the hard step. The question that decides whether a business can trust the result is: has this path earned the right to run without the model, and is it still earning it today?

Earned determinism rests on six pieces:

- **Task contracts with invariants.** Each task declares its input schema, its output schema, and the rules that must always hold.
- **Coverage envelopes.** Each codified program states exactly which input shapes it has been proven on, and handles nothing outside them.
- **Fixed pass marks.** The bar for matching the model is set before verification runs, not chosen after seeing the results.
- **Signed verification records.** Every promotion comes with a signed record of what was tested, against which data, and with what result.
- **Instant fallback.** If a codified program fails a check or sees an input outside its envelope, the request goes to the model straight away.
- **Automatic demotion.** When a codified path starts failing or shows distribution shift, it loses its status and its traffic returns to the model.

## Architecture

![Codified AI architecture: the runtime path and the codification loop](docs/architecture.png)

The eight parts, grouped by job:

| Job | Part | What it does |
| --- | --- | --- |
| Watch | **Gateway** | Every request passes through it. It routes the request and records what happened. |
| Watch | **Trace store** | Logs every model call's input, output and steps. |
| Watch | **Fingerprinter** | Turns each input into a shape signature, like "vendor A's invoice layout" or "new-hire onboarding request", so repeats can be counted. |
| Codify | **Pattern miner** | Finds shapes that recur often with consistent answers. |
| Codify | **Codifier** | A strong model writes a program offline, once per pattern, not once per request. |
| Codify | **Verifier** | Replays past requests and checks the program against the model, its test oracle, at a pass mark fixed beforehand. This is where determinism is earned. |
| Guard | **Router with coverage envelopes** | Sends a request to a codified program only if the program was proven on that shape. |
| Guard | **Runtime guard and drift monitor** | Checks every output against the task's invariants, falls back instantly, and demotes programs when inputs shift. |

The codification loop runs in the background, never while a request is waiting. A candidate goes through verification, then shadow mode, then a canary, before it is promoted into the program registry as a versioned, signed artifact.

## The codification ladder

Not every pattern should become pure code at once. A pattern can move down a ladder as the evidence builds:

1. **Cached answer.** For inputs that repeat exactly, reuse the previous verified output.
2. **Template or rules.** For inputs that share a structure, fill a template or apply extracted rules.
3. **Small fine-tuned model.** For patterns that need some learned judgement but not a frontier model. It is frozen before promotion and verified like any other rung.
4. **Pure code.** For patterns whose logic can be written out fully, calling frozen specialist models only where needed, for tasks like reading scanned text (OCR).

Every rung still has to earn its place at the fixed pass mark. Codified does not mean AI-free: narrow, frozen specialist models can stay inside a codified program. What gets removed on proven paths is open-ended large language model reasoning.

## The metric: codification rate

The **codification rate** is the share of traffic served by codified programs instead of the model. It counts only programs that have earned their place. Report it per task and per input shape, so teams can see which patterns are codified, which keep falling back, and why.

See [SPEC.md](SPEC.md) for a precise definition.

## How teams would adopt it

1. **Observe only.** Read the team's existing logs or traces, run the pattern miner, and produce a **codifiability report**: which tasks and input shapes repeat, what share of traffic could plausibly be codified, and what that would change.
2. **Inline gateway.** Once the team trusts the report, route traffic through an OpenAI-compatible gateway, a drop-in base URL change. The gateway captures traces and routes each request between codified programs and the model.

## Repository contents

| File | What it is |
| --- | --- |
| [SPEC.md](SPEC.md) | Draft v0.1 of the core formats: task contract, coverage envelope, verification record, promotion and demotion rules, codification rate. |
| [demo/](demo/) | Toy reference demo of the codification loop on synthetic multi-vendor invoices. |
| [docs/open-problems.md](docs/open-problems.md) | The seven open problems, each linked to its issue. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to propose ideas, discuss, open pull requests, and how credit works. |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Contributor Covenant 2.1. |

## Get involved

- **Pick an issue.** The [open problems](https://github.com/gradtensor/codified-ai/issues) are listed as issues. Comment on the one you care about with how you would attack it: an approach, a paper, a dataset, or a small experiment.
- **Comment on the spec.** Open an issue or pull request against [SPEC.md](SPEC.md).
- **Start small.** The good first issues [collect public datasets](https://github.com/gradtensor/codified-ai/issues/21) and [write example task contracts](https://github.com/gradtensor/codified-ai/issues/22) need no code in this repo.
- **Design partners.** If you run a high-volume workflow and want a codifiability report on your own traces, get in touch.

I will credit everyone who helps crack one of these problems in the next write-up. See the [credit policy](CONTRIBUTING.md#credit).

**Working group.** We will start a fortnightly working group once at least 6 to 8 people commit to joining. Comment on the ["Working group: sign up"](https://github.com/gradtensor/codified-ai/issues/20) issue.

## Prior art

This project builds on work by others. Promotion and demotion are not new, and neither is replacing model calls with code. The focus here is making proof the organising idea, run as a domain-agnostic, continuous loop over production traffic, with a shared metric and benchmark for how much traffic has earned the right to run on code.

- Kelsey Hightower, **Zero Token Architecture**: infer once, run everywhere. Use AI to work something out, then run the result as ordinary, predictable code. [Talk summary](https://www.wearedevelopers.com/magazine/783-infer-once-run-everywhere-zero-token-architecture)
- XY.AI Labs, Stanford, Cornell and Harvard, [Compiled AI: Deterministic Code Generation for LLM-Based Workflow Automation](https://arxiv.org/abs/2604.05150). A model generates code during a compilation phase, and the workflow then runs as static code.
- Arun Malik, [Progressive Crystallization: Turning Agent Exploration into Deterministic, Lower-Cost Workflows in Production](https://arxiv.org/abs/2607.07052). Promotes an agent's repeatedly validated behaviour into deterministic workflows and demotes workflows that regress.
- [DSPy](https://arxiv.org/abs/2310.03714). Compiling declarative language model pipelines into optimized ones.
- [TraceCompiler](https://arxiv.org/abs/2608.02680). Mines clusters of agent traces and compiles them into mostly deterministic workflows, escalating when a required branch was never observed.
- [Agent Workflow Memory](https://arxiv.org/abs/2409.07429). Induces reusable workflows from an agent's past experience.
- [Seldon Compiler](https://github.com/Deep-Insight-Labs/seldon-compiler). Turns an LLM call an application already makes into a cheaper program, measures each candidate against the original call, and keeps the original call as the fallback.

If I have missed related work, please open an issue.

## License

[Apache-2.0](LICENSE).

Maintained by Prabhu Eshwarla ([@peshwarla](https://x.com/peshwarla)).
