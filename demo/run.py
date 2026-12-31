"""Run the Codified AI invoice demo.

  python -m demo.run --offline
  python -m demo.run
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any

from demo.codifier import codify
from demo.config import (
    CODIFY_SAMPLE_SIZE,
    CONTRACT_ID,
    CONTRACT_VERSION,
    N_WEEKS,
    SEED,
    SHADOW_SIZE,
    VERIFY_HOLDOUT_SIZE,
    VOLUME_THRESHOLD,
)
from demo.drift import monitor
from demo.fingerprint import fingerprint, label_tokens
from demo.gateway import Gateway
from demo.generator import generate_stream
from demo.miner import mine
from demo.model import build_model
from demo.registry import Program, Registry
from demo.signing import sha256_text
from demo.verifier import shadow_check, verify_parser

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def background_codify(
    week: int,
    traces: list[dict[str, Any]],
    registry: Registry,
    model,
    results_dir: Path,
    attempted: set[str],
) -> dict[str, int]:
    stats = {"clusters": 0, "verified_pass": 0, "verified_fail": 0, "promoted": 0, "codifier_calls": 0}
    clusters = mine(traces, VOLUME_THRESHOLD)
    stats["clusters"] = len(clusters)
    parsers_dir = results_dir / "parsers"
    records_dir = results_dir / "records"
    parsers_dir.mkdir(parents=True, exist_ok=True)
    records_dir.mkdir(parents=True, exist_ok=True)

    promoted_fps = set()
    for program in registry.promoted():
        for shape in program.envelope.get("shapes", []):
            promoted_fps.update(shape.get("values") or [])

    for cluster in clusters:
        fp = cluster["fingerprint"]
        if fp in promoted_fps:
            continue
        # Retry failed fingerprints in later weeks; skip only if a live program covers them.
        items = cluster["traces"]
        need = CODIFY_SAMPLE_SIZE + VERIFY_HOLDOUT_SIZE + SHADOW_SIZE
        if len(items) < need:
            continue
        samples = items[:CODIFY_SAMPLE_SIZE]
        holdout = items[CODIFY_SAMPLE_SIZE : CODIFY_SAMPLE_SIZE + VERIFY_HOLDOUT_SIZE]
        shadow = items[CODIFY_SAMPLE_SIZE + VERIFY_HOLDOUT_SIZE : need]
        source, meta = codify(model, samples)
        stats["codifier_calls"] += 0 if meta.get("codifier") == "offline-synthesizer" else 1
        program_id = "prog.invoice." + fp.replace(":", "_")
        version = 1 + sum(1 for p in registry.programs.values() if p.program_id.startswith(program_id))
        program_id_v = f"{program_id}.v{version}"
        envelope = {
            "envelope_id": f"env.{program_id_v}",
            "program_id": program_id_v,
            "program_version": version,
            "contract_id": CONTRACT_ID,
            "contract_version": CONTRACT_VERSION,
            "shapes": [
                {
                    "kind": "fingerprint",
                    "fingerprint_version": "fp-demo-0.1",
                    "values": [fp],
                }
            ],
            "evidence": {
                "trace_refs": [t["trace_id"] for t in holdout],
                "trace_count": len(holdout),
            },
            "out_of_envelope_policy": "fallback_to_model",
        }
        record = verify_parser(
            source,
            holdout,
            program_id=program_id_v,
            program_version=version,
            oracle_model=getattr(model, "name", "model"),
            oracle_version=getattr(model, "version", "unknown"),
            fingerprint=fp,
            envelope=envelope,
            dataset_ref=f"traces/week<={week}/holdout/{fp}",
        )
        parser_path = parsers_dir / f"{program_id_v}.py"
        parser_path.write_text(source, encoding="utf-8")
        record_path = records_dir / f"{record['record_id']}.json"
        record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        if record["results"]["outcome"] != "pass":
            stats["verified_fail"] += 1
            attempted.add(fp)
            continue
        stats["verified_pass"] += 1
        shadow_result = shadow_check(source, shadow)
        record["shadow"] = shadow_result
        record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")
        if shadow_result["outcome"] != "pass":
            stats["verified_fail"] += 1
            continue
        envelope["verification_record"] = record["record_id"]
        program = Program(
            program_id=program_id_v,
            version=version,
            fingerprint=fp,
            family_labels=label_tokens(samples[0]["input_text"]),
            source=source,
            program_hash=sha256_text(source),
            status="promoted",
            envelope=envelope,
            record=record,
        )
        registry.add(program)
        stats["promoted"] += 1
        attempted.add(fp)
    return stats


def week_metrics(week: int, events: list[dict[str, Any]], demotions: int, promoted: int) -> dict[str, Any]:
    n = len(events)
    served_codified = [e for e in events if e["served_by"] == "codified"]
    served_model = [e for e in events if e["served_by"] == "model"]
    model_path = [e for e in events if e["served_by"] == "model"]
    return {
        "week": week,
        "requests": n,
        "served_by_codified": len(served_codified),
        "served_by_model": len(served_model),
        "codification_rate": (len(served_codified) / n) if n else 0.0,
        "model_calls": sum(1 for e in events if e["model_called"]),
        "fallback_count": sum(1 for e in events if e["fallback_reason"]),
        "envelope_misses": sum(1 for e in events if e["fallback_reason"] == "envelope_miss"),
        "guard_fallbacks": sum(1 for e in events if (e["fallback_reason"] or "").startswith("guard:")),
        "est_token_cost_usd": round(sum(e["est_cost_usd"] for e in events), 6),
        "mean_latency_ms": round(_mean([e["latency_ms"] for e in events]), 3),
        "accuracy_model_path": round(_mean([e["accuracy_vs_truth"] for e in model_path]), 6),
        "accuracy_codified_path": round(_mean([e["accuracy_vs_truth"] for e in served_codified]), 6)
        if served_codified
        else "",
        "promoted_programs": promoted,
        "demotions": demotions,
    }


def write_metrics(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run(offline: bool, results_dir: Path | None = None) -> dict[str, Any]:
    results_dir = results_dir or RESULTS
    if results_dir.exists():
        # Keep the directory, replace generated artifacts.
        for child in results_dir.iterdir():
            if child.name == ".gitkeep":
                continue
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
    results_dir.mkdir(parents=True, exist_ok=True)

    model = build_model(offline=offline)
    _, stream = generate_stream(SEED)
    registry = Registry()
    gateway = Gateway(registry, model)
    attempted: set[str] = set()
    weekly_rows: list[dict[str, Any]] = []
    all_events: list[dict[str, Any]] = []
    by_week: dict[int, list] = defaultdict(list)
    for invoice in stream:
        by_week[invoice.week].append(invoice)

    for week in range(1, N_WEEKS + 1):
        events = []
        for invoice in by_week[week]:
            events.append(gateway.handle(invoice))
        all_events.extend(events)
        bg = background_codify(week, gateway.traces, registry, model, results_dir, attempted)
        demotions = monitor(registry)
        row = week_metrics(week, events, len(demotions), len(registry.promoted()))
        row["codifier_calls"] = bg["codifier_calls"]
        row["clusters_over_threshold"] = bg["clusters"]
        row["newly_promoted"] = bg["promoted"]
        weekly_rows.append(row)
        print(
            f"week {week:02d}  codification_rate={row['codification_rate']:.3f}  "
            f"model_calls={row['model_calls']}  promoted={row['promoted_programs']}  "
            f"demotions={row['demotions']}"
        )

    write_metrics(results_dir / "metrics.csv", weekly_rows)
    summary = {
        "mode": "offline" if offline else "real",
        "oracle_model": getattr(model, "name", "model"),
        "seed": SEED,
        "weeks": N_WEEKS,
        "requests": len(all_events),
        "final_week_codification_rate": weekly_rows[-1]["codification_rate"],
        "total_model_calls": sum(r["model_calls"] for r in weekly_rows),
        "baseline_model_calls_if_never_codified": len(all_events),
        "model_call_reduction": 1.0 - (sum(r["model_calls"] for r in weekly_rows) / len(all_events)),
        "mean_accuracy_model_path": _mean(
            [e["accuracy_vs_truth"] for e in all_events if e["served_by"] == "model"]
        ),
        "mean_accuracy_codified_path": _mean(
            [e["accuracy_vs_truth"] for e in all_events if e["served_by"] == "codified"]
        ),
        "demotions": [
            {"week": r["week"], "demotions": r["demotions"]} for r in weekly_rows if r["demotions"]
        ],
        "week8_codification_rate": weekly_rows[7]["codification_rate"],
        "week7_codification_rate": weekly_rows[6]["codification_rate"],
        "week12_codification_rate": weekly_rows[11]["codification_rate"],
    }
    (results_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (results_dir / "MODE.txt").write_text(
        (
            "These committed results were produced in OFFLINE mode with the deterministic mock model.\n"
            if offline
            else f"These committed results were produced in REAL mode with model {getattr(model, 'name', '')}.\n"
        ),
        encoding="utf-8",
    )

    from demo.charts import write_chart, write_gif

    write_chart(weekly_rows, results_dir / "codification_rate.png", mode=summary["mode"])
    write_gif(weekly_rows, results_dir / "demo.gif", mode=summary["mode"])
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Codified AI invoice extraction demo")
    parser.add_argument("--offline", action="store_true", help="Use the deterministic mock model")
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args(argv)
    summary = run(offline=args.offline, results_dir=args.results)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
