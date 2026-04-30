#!/usr/bin/env python3
"""Generate publication-quality graphs from outputs/*_eval_*.json for the
REU research poster. Reads only the latest of each evaluator's JSON output
and writes PNGs at 300 DPI to outputs/figures/.
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"
FIG_DIR = OUTPUTS_DIR / "figures"
FIG_DIR.mkdir(exist_ok=True)

ACCENT = "#2563EB"
ACCENT_LIGHT = "#93C5FD"
NEUTRAL = "#6B7280"
NEUTRAL_LIGHT = "#D1D5DB"
SUCCESS = "#16A34A"
DANGER = "#DC2626"
WARN = "#D97706"
TEXT = "#111827"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 12,
    "axes.titlesize": 16,
    "axes.titleweight": "bold",
    "axes.labelsize": 13,
    "axes.labelcolor": TEXT,
    "axes.edgecolor": NEUTRAL,
    "axes.linewidth": 1.0,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": TEXT,
    "ytick.color": TEXT,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "legend.fontsize": 11,
    "legend.frameon": False,
    "figure.dpi": 100,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})


def find_latest(prefix: str) -> Path:
    matches = sorted(OUTPUTS_DIR.glob(f"{prefix}_*.json"))
    if not matches:
        raise FileNotFoundError(f"No {prefix}_*.json found in {OUTPUTS_DIR}")
    return matches[-1]


def load(prefix: str) -> dict:
    return json.loads(find_latest(prefix).read_text())


def graph_integrity_audit_and_tamper(integrity: dict, out_path: Path):
    audit = integrity["audit_summary"]
    tamper = integrity["tamper_detection_test"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 6),
                                    gridspec_kw={"width_ratios": [1.4, 1]})

    # Left: audit breakdown
    cats = ["Verified", "Tampered", "Unlogged", "Missing\nDescription"]
    vals = [audit["verified"], audit["tampered"],
            audit["unlogged"], audit["missing_description"]]
    colors = [SUCCESS, DANGER, NEUTRAL, NEUTRAL_LIGHT]
    bars = ax1.bar(cats, vals, color=colors, edgecolor="white", linewidth=1.5)
    ax1.set_ylabel(f"Jobs (n = {audit['total_sampled']} sampled)")
    ax1.set_title("Integrity Audit Outcomes")
    ax1.set_ylim(0, max(vals) * 1.15 if max(vals) > 0 else 1)
    for bar, v in zip(bars, vals):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + max(vals) * 0.02,
                 str(v), ha="center", va="bottom", fontsize=12, fontweight="bold")
    ax1.text(0.98, 0.95,
             f"Hash match rate: {audit['hash_match_rate']:.1%}",
             transform=ax1.transAxes, ha="right", va="top",
             fontsize=12, fontweight="bold", color=SUCCESS,
             bbox=dict(boxstyle="round,pad=0.4", facecolor="#F0FDF4",
                       edgecolor=SUCCESS, linewidth=1))

    # Right: tamper detection
    detected = sum(1 for t in tamper if t["detected"])
    missed = len(tamper) - detected
    ax2.bar(["Detected", "Missed"], [detected, missed],
            color=[SUCCESS, DANGER], edgecolor="white", linewidth=1.5)
    ax2.set_ylabel(f"Jobs (n = {len(tamper)} tamper trials)")
    ax2.set_title("Tamper Detection")
    ax2.set_ylim(0, max(detected, missed, 1) * 1.25)
    for i, v in enumerate([detected, missed]):
        ax2.text(i, v + max(detected, missed, 1) * 0.03, str(v),
                 ha="center", va="bottom", fontsize=12, fontweight="bold")
    rate = detected / len(tamper) if tamper else 0
    ax2.text(0.5, 0.95, f"Detection rate: {rate:.0%}",
             transform=ax2.transAxes, ha="center", va="top",
             fontsize=12, fontweight="bold", color=SUCCESS,
             bbox=dict(boxstyle="round,pad=0.4", facecolor="#F0FDF4",
                       edgecolor=SUCCESS, linewidth=1))

    fig.suptitle("Blockchain Integrity Layer Performance",
                 fontsize=18, fontweight="bold", y=1.02)
    fig.savefig(out_path)
    plt.close(fig)


def graph_recommender_diversity_and_overlap(rec: dict, out_path: Path):
    profiles = rec["per_profile"]
    names = [p["profile_name"] for p in profiles]
    tfidf_div = [p["tfidf_diversity"] for p in profiles]
    emb_div = [p["embeddings_diversity"] for p in profiles]
    overlap = [p["overlap"] for p in profiles]

    x = np.arange(len(names))
    width = 0.27

    fig, ax = plt.subplots(figsize=(13, 6.5))
    b1 = ax.bar(x - width, tfidf_div, width, label="TF-IDF diversity",
                color=ACCENT, edgecolor="white", linewidth=1.2)
    b2 = ax.bar(x, emb_div, width, label="Embeddings diversity",
                color=ACCENT_LIGHT, edgecolor="white", linewidth=1.2)
    b3 = ax.bar(x + width, overlap, width, label="Cross-method overlap",
                color=NEUTRAL, edgecolor="white", linewidth=1.2)

    for bars in (b1, b2, b3):
        for b in bars:
            h = b.get_height()
            ax.text(b.get_x() + b.get_width() / 2, h + 0.15, f"{int(h)}",
                    ha="center", va="bottom", fontsize=11, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(names)
    ax.set_ylabel("Count (out of top 10)")
    ax.set_ylim(0, 11)
    ax.set_yticks(range(0, 11, 2))
    ax.set_title("Recommender Diversity and Cross-Method Overlap by Profile",
                 pad=40)
    ax.legend(loc="lower center", ncol=3, bbox_to_anchor=(0.5, 1.02),
              frameon=False)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    ax.set_axisbelow(True)

    agg = rec["aggregates"]
    fig.text(0.5, -0.04,
             f"Averages across {len(profiles)} profiles    "
             f"TF-IDF diversity: {agg['avg_tfidf_diversity']:.1f}    "
             f"Embeddings diversity: {agg['avg_embeddings_diversity']:.1f}    "
             f"Overlap: {agg['avg_overlap']:.1f} / 10",
             ha="center", fontsize=11, color=NEUTRAL)
    fig.savefig(out_path)
    plt.close(fig)


def graph_recommender_score_curves(rec: dict, out_path: Path):
    profiles = rec["per_profile"]
    fig, axes = plt.subplots(1, len(profiles), figsize=(15, 5), sharey=False)

    for ax, p in zip(axes, profiles):
        tfidf_scores = [j["score"] for j in p["tfidf_top_n"]]
        emb_scores = [j["score"] for j in p["embeddings_top_n"]]
        ranks = list(range(1, len(tfidf_scores) + 1))

        ax.plot(ranks, tfidf_scores, marker="o", color=ACCENT,
                linewidth=2.0, markersize=6, label="TF-IDF")
        ax.plot(ranks, emb_scores, marker="s", color=NEUTRAL,
                linewidth=2.0, markersize=6, label="Embeddings")

        ax.set_title(p["profile_name"], fontsize=14)
        ax.set_xlabel("Rank in top 10")
        ax.set_xticks(ranks)
        ax.set_ylim(0, max(max(tfidf_scores), max(emb_scores)) * 1.15)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        ax.set_axisbelow(True)

    axes[0].set_ylabel("Cosine similarity score")
    axes[0].legend(loc="upper right")
    fig.suptitle("Top-10 Similarity Scores: TF-IDF vs. Sentence Embeddings",
                 fontsize=17, fontweight="bold", y=1.02)
    fig.savefig(out_path)
    plt.close(fig)


def graph_validation_labeled_confusion(val: dict, out_path: Path):
    cases = val["labeled_accuracy"]["per_case_results"]
    labels = ["pass", "flag", "fail"]
    matrix = np.zeros((3, 3), dtype=int)
    for c in cases:
        i = labels.index(c["expected"])
        j = labels.index(c["actual"])
        matrix[i, j] += 1

    fig, ax = plt.subplots(figsize=(8, 7))
    im = ax.imshow(matrix, cmap="Blues", vmin=0, vmax=max(matrix.max(), 1))

    for i in range(3):
        for j in range(3):
            v = matrix[i, j]
            color = "white" if v > matrix.max() * 0.55 else TEXT
            ax.text(j, i, str(v), ha="center", va="center",
                    fontsize=22, fontweight="bold", color=color)

    ax.set_xticks(range(3))
    ax.set_yticks(range(3))
    ax.set_xticklabels([f"Predicted\n{l}" for l in labels])
    ax.set_yticklabels([f"Expected\n{l}" for l in labels])
    ax.set_xlabel("Validator output", fontsize=13, labelpad=10)
    ax.set_ylabel("Hand-labeled ground truth", fontsize=13, labelpad=10)

    accuracy = val["labeled_accuracy"]["accuracy"]
    fp = val["labeled_accuracy"]["false_positives"]
    fn = val["labeled_accuracy"]["false_negatives"]
    n = val["labeled_accuracy"]["total_labeled"]

    ax.set_title(
        f"Link Validator on Hand-Labeled Test Set (n = {n})\n"
        f"Accuracy: {accuracy:.0%}    "
        f"False positives: {fp}    False negatives: {fn}",
        fontsize=14, pad=18)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Cases", rotation=270, labelpad=15)

    fig.savefig(out_path)
    plt.close(fig)


def main():
    val = load("validation_eval")
    rec = load("recommender_eval")
    integ = load("integrity_eval")

    targets = [
        ("graph_integrity_audit_and_tamper.png",
         lambda: graph_integrity_audit_and_tamper(
             integ, FIG_DIR / "graph_integrity_audit_and_tamper.png")),
        ("graph_recommender_diversity_and_overlap.png",
         lambda: graph_recommender_diversity_and_overlap(
             rec, FIG_DIR / "graph_recommender_diversity_and_overlap.png")),
        ("graph_recommender_tfidf_vs_embeddings_score_curves.png",
         lambda: graph_recommender_score_curves(
             rec, FIG_DIR / "graph_recommender_tfidf_vs_embeddings_score_curves.png")),
        ("graph_validation_labeled_confusion_matrix.png",
         lambda: graph_validation_labeled_confusion(
             val, FIG_DIR / "graph_validation_labeled_confusion_matrix.png")),
    ]

    for name, fn in targets:
        fn()
        print(f"  Wrote {FIG_DIR / name}")

    print("\nAll figures saved to outputs/figures/")


if __name__ == "__main__":
    main()
