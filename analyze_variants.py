"""Reproducible, paired word-count experiments for regex Boggle.

Variants share randomly rolled standard boards and prefixes of a uniformly
shuffled list of tile positions. These measure the effect of *guaranteeing*
special tiles. The physical_dot_face variant instead changes one A face on one
die and replays the same roll, so a special tile appears only about 1/6 of rolls.

Run ``python3 analyze_variants.py --boards 1000 --seed 20261128``. Results are
written to ``results/variant_summary.json`` and ``results/variant_boards.csv``.
Only the Python standard library is required.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import sys
import time

from generate_words import BoggleSolver, STANDARD_DIES, generate_boggleboard


@dataclass(frozen=True)
class Variant:
    name: str
    tile: str | None = None
    count: int = 0
    policy: dict = field(default_factory=dict)
    physical_dot_face: bool = False


VARIANTS = (
    Variant("standard"),
    Variant("physical_dot_face", ".", 1, physical_dot_face=True),
    Variant("one_dot", ".", 1),
    Variant("two_dots", ".", 2),
    Variant("three_dots", ".", 3),
    Variant("one_vowel_class", "[aeiou]", 1),
    Variant("two_vowel_classes", "[aeiou]", 2),
    Variant("one_two_letter_class", "[ae]", 1),
    Variant("one_three_letter_class", "[rst]", 1),
    Variant("one_optional_operator", "?", 1),
    Variant("one_star_operator", "*", 1),
    Variant("one_plus_operator", "+", 1),
    Variant("one_range_operator", "-", 1),
    Variant("one_bounded_sequence", ".{1,2}", 1),
    Variant("one_dot_three_literals", ".", 1, {"min_literal_tiles": 3}),
)


def percentile(values: list[float], proportion: float) -> float:
    """Linearly interpolate the empirical quantile, including both endpoints."""
    if not values:
        raise ValueError("cannot calculate a percentile of no values")
    ordered = sorted(values)
    index = proportion * (len(ordered) - 1)
    lower = math.floor(index)
    upper = math.ceil(index)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def describe(values: list[int | float]) -> dict:
    mean = statistics.mean(values)
    deviation = statistics.stdev(values) if len(values) > 1 else 0.0
    error = 1.96 * deviation / math.sqrt(len(values))
    return {
        "n": len(values),
        "mean": mean,
        "sample_sd": deviation,
        "mean_95pct_normal_ci": [mean - error, mean + error],
        "min": min(values),
        "p10": percentile(values, 0.10),
        "median": statistics.median(values),
        "p90": percentile(values, 0.90),
        "p95": percentile(values, 0.95),
        "max": max(values),
    }


def boggle_points(word: str) -> int:
    length = len(word)
    if length < 3:
        return 0
    if length <= 4:
        return 1
    return {5: 2, 6: 3, 7: 5}.get(length, 11)


def position_type(position: int) -> str:
    row, column = divmod(position, 4)
    boundary_count = int(row in (0, 3)) + int(column in (0, 3))
    return {0: "center", 1: "edge", 2: "corner"}[boundary_count]


def word_metrics(words: set[str], without_special: set[str], baseline: set[str]) -> dict:
    metrics = {}
    for minimum in (3, 4):
        selected = {word for word in words if len(word) >= minimum}
        required = selected - without_special
        suffix = f"{minimum}plus"
        metrics[f"words_{suffix}"] = len(selected)
        metrics[f"requires_special_{suffix}"] = len(required)
        metrics[f"new_vs_standard_{suffix}"] = len(selected - baseline)
        metrics[f"lost_vs_standard_{suffix}"] = sum(
            len(word) >= minimum and word not in words for word in baseline
        )
        metrics[f"points_{suffix}"] = sum(map(boggle_points, selected))
    return metrics


def summarize(records: list[dict], selected_variants: tuple[Variant, ...]) -> dict:
    baseline = {row["board_id"]: row for row in records if row["variant"] == "standard"}
    output = {}
    for variant in selected_variants:
        rows = [row for row in records if row["variant"] == variant.name]
        details = {"replacement_tile": variant.tile, "replacement_count": variant.count,
                   "policy": variant.policy, "physical_dot_face": variant.physical_dot_face,
                   "special_present_boards": sum(bool(row["replacement_positions"]) for row in rows),
                   "lengths": {}}
        for minimum in (3, 4):
            suffix = f"{minimum}plus"
            values = [row[f"words_{suffix}"] for row in rows]
            original = [baseline[row["board_id"]][f"words_{suffix}"] for row in rows]
            differences = [new - old for new, old in zip(values, original)]
            ratios = [new / old for new, old in zip(values, original) if old]
            required = [row[f"requires_special_{suffix}"] for row in rows]
            details["lengths"][suffix] = {
                "word_count": describe(values),
                "paired_delta": describe(differences),
                "ratio_of_means": sum(values) / sum(original) if sum(original) else None,
                "paired_ratio_nonzero_baselines": describe(ratios) if ratios else None,
                "required_special_word_count": describe(required),
                "required_special_share_pooled": sum(required) / sum(values) if sum(values) else 0,
                "new_vs_standard": describe([row[f"new_vs_standard_{suffix}"] for row in rows]),
                "lost_vs_standard": describe([row[f"lost_vs_standard_{suffix}"] for row in rows]),
                "total_possible_points": describe([row[f"points_{suffix}"] for row in rows]),
            }
        if variant.name == "one_dot":
            details["position_strata"] = {}
            for category in ("corner", "edge", "center"):
                subset = [row for row in rows if row["first_position_type"] == category]
                if subset:
                    details["position_strata"][category] = {
                        "word_count_3plus": describe([row["words_3plus"] for row in subset]),
                        "paired_delta_3plus": describe([
                            row["words_3plus"] - baseline[row["board_id"]]["words_3plus"]
                            for row in subset
                        ]),
                    }
        output[variant.name] = details
    return output


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args: argparse.Namespace) -> dict:
    if args.boards < 1:
        raise ValueError("--boards must be positive")
    names = set(args.variants.split(",")) if args.variants else {v.name for v in VARIANTS}
    unknown = names - {v.name for v in VARIANTS}
    if unknown:
        raise ValueError(f"unknown variants: {', '.join(sorted(unknown))}")
    names.add("standard")
    selected = tuple(v for v in VARIANTS if v.name in names)
    rng = random.Random(args.seed)
    # Importing and dictionary loading happen before timing the actual solves.
    solver = BoggleSolver()
    started = time.monotonic()
    records = []
    for board_id in range(args.boards):
        roll_state = rng.getstate()
        board = generate_boggleboard(STANDARD_DIES, rng=rng)
        positions = list(range(16))
        rng.shuffle(positions)
        baseline = set(solver.find_words(board))
        without_cache = {}
        for variant in selected:
            modified = [row[:] for row in board]
            replaced = positions[:variant.count]
            if variant.physical_dot_face:
                altered_dice = [list(die) for die in STANDARD_DIES]
                altered_dice[0][0] = "."
                paired_rng = random.Random()
                paired_rng.setstate(roll_state)
                modified = generate_boggleboard(altered_dice, rng=paired_rng)
                replaced = [p for p in range(16) if board[p // 4][p % 4] != modified[p // 4][p % 4]]
            else:
                for position in replaced:
                    row, column = divmod(position, 4)
                    modified[row][column] = variant.tile
            if variant.name == "standard" or (variant.physical_dot_face and not replaced):
                words = baseline
                without_special = baseline
            else:
                words = set(solver.find_words(modified, **variant.policy))
                # These paths never touch a replaced square. They are the same
                # for any special tile with the same replacement positions.
                cache_key = (tuple(replaced), tuple(sorted(variant.policy.items())))
                if cache_key not in without_cache:
                    without_cache[cache_key] = set(solver.find_words(
                        modified, max_special_tiles=0, **variant.policy
                    ))
                without_special = without_cache[cache_key]
            record = {
                "board_id": board_id,
                "variant": variant.name,
                "board": "/".join(" ".join(row) for row in board),
                "replacement_positions": " ".join(map(str, replaced)),
                "removed_tiles": " ".join(board[p // 4][p % 4] for p in replaced),
                "first_position_type": position_type(replaced[0]) if replaced else "",
            }
            record.update(word_metrics(words, without_special, baseline))
            records.append(record)
        if args.progress_every and (board_id + 1) % args.progress_every == 0:
            print(f"{board_id + 1}/{args.boards} boards; {time.monotonic() - started:.1f}s", file=sys.stderr, flush=True)
    elapsed = time.monotonic() - started
    root = Path(__file__).resolve().parent
    dictionary = root / "scrabble_official_enable1.txt"
    result = {
        "metadata": {
            "boards": args.boards, "seed": args.seed, "elapsed_seconds": elapsed,
            "python": sys.version.split()[0],
            "dictionary": dictionary.name, "dictionary_sha256": sha256(dictionary),
            "solver_sha256": sha256(root / "generate_words.py"),
            "experiment_sha256": sha256(Path(__file__).resolve()),
            "minimum_word_length": 3, "minimum_tiles": 1,
            "board_shape": [4, 4], "standard_dice": STANDARD_DIES,
            "sampling": "Paired standard dice rolls; uniformly shuffled replacement positions and exactly k guaranteed specials, except physical_dot_face which replaces only die 0 face 0 and replays the identical roll.",
            "quantiles": "Linear interpolation at (N-1)*p.",
            "confidence_intervals": "Normal approximation for Monte Carlo means; not player-performance intervals.",
            "caveats": [
                "All bundled dictionary words count equally; this measures opportunity, not recognition or fun.",
                "Replacement removes an existing face; a dot matches one letter and does not stand for the two-letter Qu tile.",
                "Three letters are required, not three tiles, unless a variant adds a tile restriction.",
                "one_dot_three_literals requires three alphabetic board faces on every path; this also excludes ordinary Qu+A two-tile words.",
                "3+ and 4+ use identical solves; 4+ is filtered by expanded word length.",
                "Postfix operators and infix ranges consume board squares according to solver semantics.",
                "A single changed face on a die appears only one sixth of rolls; these guaranteed-tile effects must not be applied to every roll.",
                "No bulk run of unbounded sequence tiles: a lone .* or .+ can already cover the entire dictionary under length-only rules.",
            ],
        },
        "variants": summarize(records, selected),
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / "variant_summary.json"
    csv_path = args.output_dir / "variant_boards.csv"
    json_path.write_text(json.dumps(result, indent=2) + "\n")
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(f"{'variant':30s} {'mean 3+':>9s} {'median':>8s} {'p90':>8s} {'x base':>8s} {'mean 4+':>9s}")
    for name, info in result["variants"].items():
        three = info["lengths"]["3plus"]
        four = info["lengths"]["4plus"]
        count = three["word_count"]
        print(f"{name:30s} {count['mean']:9.1f} {count['median']:8.1f} {count['p90']:8.1f} {three['ratio_of_means']:8.2f} {four['word_count']['mean']:9.1f}")
    print(f"Wrote {json_path} and {csv_path}; {elapsed:.1f}s elapsed")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--boards", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20261128)
    parser.add_argument("--variants", help="Comma-separated names; standard is always included.")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "results")
    parser.add_argument("--progress-every", type=int, default=25)
    args = parser.parse_args()
    try:
        run(args)
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
