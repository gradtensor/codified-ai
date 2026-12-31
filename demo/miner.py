"""Pattern miner: group traces by layout fingerprint."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from demo.config import VOLUME_THRESHOLD


def mine(traces: list[dict[str, Any]], threshold: int = VOLUME_THRESHOLD) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for trace in traces:
        if trace.get("model_output") is None:
            continue
        groups[trace["fingerprint"]].append(trace)
    clusters = []
    for fp, items in groups.items():
        if len(items) < threshold:
            continue
        clusters.append(
            {
                "fingerprint": fp,
                "count": len(items),
                "labels": items[0].get("labels") or [],
                "traces": items,
            }
        )
    clusters.sort(key=lambda c: c["count"], reverse=True)
    return clusters
