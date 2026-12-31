"""Charts for the demo: weekly codification rate and a phone-readable GIF."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import PillowWriter
from PIL import Image


def write_chart(rows: list[dict], path: Path, mode: str) -> None:
    weeks = [r["week"] for r in rows]
    rates = [r["codification_rate"] for r in rows]
    calls = [r["model_calls"] for r in rows]
    fig, ax1 = plt.subplots(figsize=(10, 5.5))
    ax1.plot(weeks, rates, marker="o", color="#1f4e79", linewidth=2.4, label="Codification rate")
    ax1.set_xlabel("Week")
    ax1.set_ylabel("Codification rate", color="#1f4e79")
    ax1.set_ylim(-0.05, 1.05)
    ax1.set_xticks(weeks)
    ax2 = ax1.twinx()
    ax2.plot(weeks, calls, marker="s", color="#b85c38", linewidth=2.0, label="Model calls")
    ax2.set_ylabel("Model calls", color="#b85c38")
    # Annotate drift if week 8 is present.
    if 8 in weeks:
        ax1.axvline(8, color="#666666", linestyle="--", linewidth=1)
        y = rates[weeks.index(8)]
        ax1.annotate(
            "Drift: two high-volume\nvendors change layout",
            xy=(8, y),
            xytext=(3.2, 0.42),
            fontsize=9,
            arrowprops={"arrowstyle": "->", "color": "#333333"},
        )
    if 12 in weeks and rates[-1] > rates[weeks.index(8)]:
        ax1.annotate(
            "Recovery after re-codify",
            xy=(12, rates[-1]),
            xytext=(9.4, 0.95),
            fontsize=9,
            arrowprops={"arrowstyle": "->", "color": "#333333"},
        )
    ax1.set_title(f"Codified AI demo ({mode} mode): codification rate and model calls")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def write_gif(rows: list[dict], path: Path, mode: str) -> None:
    frames: list[Image.Image] = []
    # Title card
    frames.append(_card(rows, upto=0, mode=mode, title=True))
    for i in range(1, len(rows) + 1):
        frames.append(_card(rows, upto=i, mode=mode, title=False))
    frames.append(_card(rows, upto=len(rows), mode=mode, title=False, closing=True))
    # About 20 seconds: 14 frames * 1400 ms ≈ 19.6 s
    duration = 1400
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=duration,
        loop=0,
    )


def _card(rows: list[dict], upto: int, mode: str, title: bool, closing: bool = False) -> Image.Image:
    fig = plt.figure(figsize=(7.2, 12.8), dpi=100)
    fig.patch.set_facecolor("#f7f4ee")
    ax = fig.add_axes([0.08, 0.08, 0.84, 0.84])
    ax.set_facecolor("#f7f4ee")
    ax.axis("off")
    if title:
        ax.text(0.5, 0.72, "Codified AI", ha="center", va="center", fontsize=32, fontweight="bold", color="#1f4e79")
        ax.text(0.5, 0.60, "Invoice extraction demo", ha="center", va="center", fontsize=20, color="#333333")
        ax.text(0.5, 0.48, f"{mode} mode", ha="center", va="center", fontsize=18, color="#b85c38")
        ax.text(
            0.5,
            0.32,
            "Watch the codification rate\nrise, dip at drift, then recover.",
            ha="center",
            va="center",
            fontsize=16,
            color="#333333",
        )
    else:
        shown = rows[:upto]
        current = shown[-1]
        ax.text(0.0, 0.96, f"Week {current['week']} of {len(rows)}", fontsize=26, fontweight="bold", color="#1f4e79")
        ax.text(0.0, 0.88, f"{mode} mode", fontsize=16, color="#b85c38")
        ax.text(0.0, 0.78, "Codification rate", fontsize=16, color="#333333")
        ax.text(0.0, 0.70, f"{current['codification_rate'] * 100:.1f}%", fontsize=40, fontweight="bold", color="#1f4e79")
        ax.text(0.0, 0.62, f"Model calls this week: {current['model_calls']}", fontsize=18, color="#333333")
        acc_c = current["accuracy_codified_path"]
        acc_c_s = f"{float(acc_c) * 100:.1f}%" if acc_c != "" else "n/a"
        ax.text(0.0, 0.56, f"Codified path accuracy: {acc_c_s}", fontsize=16, color="#333333")
        ax.text(
            0.0,
            0.50,
            f"Model path accuracy: {float(current['accuracy_model_path']) * 100:.1f}%",
            fontsize=16,
            color="#333333",
        )
        ax.text(0.0, 0.44, f"Promoted programs: {current['promoted_programs']}", fontsize=16, color="#333333")
        ax.text(0.0, 0.38, f"Demotions this week: {current['demotions']}", fontsize=16, color="#333333")
        if current["week"] == 8:
            ax.text(0.0, 0.31, "Drift week: two high-volume\nvendors changed layout.", fontsize=15, color="#b85c38")
        # sparkline
        spark = fig.add_axes([0.12, 0.10, 0.76, 0.18])
        spark.set_facecolor("#f7f4ee")
        spark.plot([r["week"] for r in shown], [r["codification_rate"] for r in shown], color="#1f4e79", linewidth=3)
        spark.set_xlim(1, len(rows))
        spark.set_ylim(0, 1)
        spark.set_xticks(list(range(1, len(rows) + 1)))
        spark.tick_params(labelsize=10)
        spark.set_ylabel("rate", fontsize=11)
        if closing:
            ax.text(0.0, 0.31, "End of the 12-week stream.", fontsize=15, color="#1f4e79")
    fig.canvas.draw()
    image = Image.frombuffer("RGBA", fig.canvas.get_width_height(), fig.canvas.buffer_rgba(), "raw", "RGBA", 0, 1)
    image = image.convert("RGB")
    plt.close(fig)
    return image
