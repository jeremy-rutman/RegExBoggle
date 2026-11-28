"""Optional distribution chart for the paired experiments (needs matplotlib).

Run ``python3 plot_results.py`` after ``analyze_variants.py`` finishes. The
solver, experiments, and tests do not require this plotting dependency.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path


LABELS = {
    "standard": "Ordinary Boggle",
    "physical_dot_face": "One modified die face: '.'",
    "one_dot": "1 dot '.'",
    "two_dots": "2 dots '.'",
    "three_dots": "3 dots '.'",
    "one_vowel_class": "1 vowel class [aeiou]",
    "two_vowel_classes": "2 vowel classes [aeiou]",
    "one_two_letter_class": "1 two-letter class [ae]",
    "one_three_letter_class": "1 three-letter class [rst]",
    "one_optional_operator": "1 postfix '?' operator",
    "one_star_operator": "1 postfix '*' operator",
    "one_plus_operator": "1 postfix '+' operator",
    "one_range_operator": "1 infix range '-' operator",
    "one_bounded_sequence": "1 sequence face '.{1,2}'",
    "one_dot_three_literals": "1 dot, ≥3 literal tiles required",
}


def percentile(values: list[int], fraction: float) -> float:
    ordered = sorted(values)
    index = fraction * (len(ordered) - 1)
    low, high = math.floor(index), math.ceil(index)
    return ordered[low] + (ordered[high] - ordered[low]) * (index - low)


def _color(name: str) -> str:
    if name == "standard":
        return "#657381"
    if name == "physical_dot_face":
        return "#96a5b3"
    if "class" in name:
        return "#329689"
    if "dot" in name:
        return "#dd9d43"
    if "bounded" in name:
        return "#cf7372"
    return "#8c7cad"


def plot_results(directory: Path, *, svg: bool = True) -> list[Path]:
    """Read completed CSV/JSON results, verify agreement, and draw box plots."""
    try:
        import matplotlib
    except ImportError as error:
        raise SystemExit("Optional plotting requires matplotlib: pip install matplotlib") from error
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FixedLocator, FuncFormatter

    summary = json.loads((directory / "variant_summary.json").read_text(encoding="utf-8"))
    variants = summary["variants"]
    values: dict[str, list[int]] = {name: [] for name in variants}
    with (directory / "variant_boards.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["variant"] in values:
                count = int(row["words_3plus"])
                if count < 0:
                    raise ValueError("Word counts cannot be negative")
                values[row["variant"]].append(count)

    stats = []
    for name, counts in values.items():
        expected = variants[name]["lengths"]["3plus"]["word_count"]
        if not counts or len(counts) != expected["n"]:
            raise ValueError(f"CSV/summary sample-size mismatch for {name}")
        median = percentile(counts, 0.5)
        if not math.isclose(median, expected["median"]):
            raise ValueError(f"CSV/summary median mismatch for {name}")
        stats.append({
            "name": name,
            "label": LABELS.get(name, name.replace("_", " ")),
            "med": median,
            "q1": percentile(counts, 0.25),
            "q3": percentile(counts, 0.75),
            "whislo": percentile(counts, 0.10),
            "whishi": percentile(counts, 0.90),
            "fliers": [],
        })
    # Sort by observed median so the size of each effect is easy to compare.
    stats.sort(key=lambda item: item["med"])

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.spines.left": False, "axes.edgecolor": "#b6bec6",
        "text.color": "#24313e", "axes.labelcolor": "#24313e",
        "xtick.color": "#56616c", "ytick.color": "#24313e",
        "svg.fonttype": "none",
    })
    figure, axis = plt.subplots(figsize=(12, max(6.0, 2.3 + 0.42 * len(stats))))
    figure.patch.set_facecolor("white")
    figure.subplots_adjust(left=0.32, right=0.88, top=0.83, bottom=0.16)
    artists = axis.bxp(stats, vert=False, patch_artist=True, showfliers=False,
                       widths=0.55,
                       boxprops={"edgecolor": "#ffffff", "linewidth": 0.8},
                       medianprops={"color": "#24313e", "linewidth": 1.8},
                       whiskerprops={"color": "#697580", "linewidth": 1.2},
                       capprops={"color": "#697580", "linewidth": 1.2})
    for patch, item in zip(artists["boxes"], stats):
        patch.set_facecolor(_color(item["name"]))
        patch.set_alpha(0.83)
    axis.invert_yaxis()
    axis.tick_params(axis="y", length=0, pad=13)
    axis.set_axisbelow(True)
    axis.grid(axis="x", color="#e4e8eb", linewidth=0.8)

    positive = min(item["whislo"] for item in stats) > 0
    if positive:
        axis.set_xscale("log")
        lower = max(1, min(item["whislo"] for item in stats) / 1.3)
    else:
        axis.set_xscale("symlog", linthresh=1)
        lower = 0
    upper = max(2, max(item["whishi"] for item in stats) * 1.35)
    axis.set_xlim(lower, upper)
    candidates = [0] if not positive else []
    for power in range(0, math.ceil(math.log10(upper)) + 1):
        candidates.extend([10 ** power, 3 * 10 ** power])
    ticks = [value for value in candidates if lower <= value <= upper]
    axis.xaxis.set_major_locator(FixedLocator(ticks))
    axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
    axis.minorticks_off()
    axis.set_xlabel("Unique dictionary words per board (log scale)" if positive else
                    "Unique dictionary words per board (symlog scale; linear from 0 to 1)",
                    labelpad=13)

    for position, item in enumerate(stats, start=1):
        axis.text(1.025, position, f"{item['med']:,.0f}",
                  transform=axis.get_yaxis_transform(), ha="left", va="center",
                  fontsize=11, fontweight="bold", clip_on=False)
    axis.text(1.025, 1.03, "Median", transform=axis.transAxes, fontsize=10,
              ha="left", color="#56616c", clip_on=False)

    metadata = summary["metadata"]
    figure.text(0.055, 0.945, "Regex Boggle: available words by tile rule",
                fontsize=20, fontweight="bold", ha="left")
    figure.text(0.055, 0.900,
                f"3+ letters  ·  {metadata['boards']:,} paired boards  ·  "
                f"seed {metadata['seed']}  ·  bundled ENABLE1 dictionary",
                fontsize=11, color="#56616c", ha="left")
    figure.text(0.055, 0.075,
                "Boxes: middle 50% of boards. Whiskers: 10th–90th percentiles. "
                "Words count once per board.", fontsize=10, color="#56616c", ha="left")
    figure.text(0.055, 0.045,
                "Special tiles are guaranteed replacements, except the modified die face, "
                "which produces a dot on roughly 1 in 6 rolls.",
                fontsize=10, color="#56616c", ha="left")

    outputs = [directory / "word_count_comparison.png"]
    figure.savefig(outputs[0], dpi=180, facecolor="white")
    if svg:
        outputs.append(directory / "word_count_comparison.svg")
        figure.savefig(outputs[-1], facecolor="white")
    plt.close(figure)
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path,
                        default=Path(__file__).resolve().parent / "results")
    parser.add_argument("--no-svg", action="store_true", help="write only the PNG chart")
    args = parser.parse_args()
    for path in plot_results(args.directory, svg=not args.no_svg):
        print(path)


if __name__ == "__main__":
    main()
