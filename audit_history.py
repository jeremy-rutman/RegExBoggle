"""Recount historical literal/dot boards without modifying the original logs.

Run ``python3 audit_history.py`` to write ``results/history_audit.json``.
Hyphen records are checked for duplicates but deliberately not recounted: the
old solver imposed extra source-pattern restrictions that are no longer rules.
"""
from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import statistics

from generate_words import BoggleSolver, DICTIONARY_PATH, read_dictionary


ROOT = Path(__file__).resolve().parent
README_EXAMPLES = (
    ("historical_easiest", 236, "R E S C H G N E I R A T P B E T"),
    ("historical_hardest", 9, "S S X K D S N T W V G T H A Z W"),
)


@dataclass(frozen=True)
class HistoryRow:
    line: int
    section: int
    cells: tuple[str, ...]
    reported_count: int
    words: tuple[str, ...]

    @property
    def kind(self) -> str:
        if "-" in self.cells:
            return "hyphen"
        return "dot" if "." in self.cells else "ordinary"


def parse_history(path: Path) -> tuple[list[HistoryRow], list[dict], list[dict]]:
    """Read complete rows, preserving line numbers and incomplete-row evidence."""
    rows: list[HistoryRow] = []
    sections: list[dict] = []
    incomplete: list[dict] = []
    section = -1
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("Dies"):
            section += 1
            sections.append({"section": section, "line": line_number,
                             "dice": line.removeprefix("Dies")})
        elif line.startswith("board:"):
            cells = tuple(line.partition("\t")[0].removeprefix("board:").split())
            count_match = re.search(r"\bn_words (\d+)\b", line)
            try:
                if len(cells) != 16:
                    raise ValueError("board does not contain sixteen tiles")
                if count_match is None or "words:" not in line:
                    raise ValueError("unfinished row: missing count or word list")
                words = ast.literal_eval(line.partition("words:")[2])
                if not isinstance(words, list) or any(not isinstance(w, str) for w in words):
                    raise ValueError("word list must be a list of strings")
            except (ValueError, SyntaxError) as error:
                incomplete.append({"line": line_number, "section": section,
                                   "board": list(cells), "reason": str(error)})
                continue
            rows.append(HistoryRow(line_number, section, cells,
                                   int(count_match.group(1)), tuple(words)))
    return rows, sections, incomplete


def distribution(values: list[int]) -> dict:
    """Use linear-interpolated sample percentiles, matching the main analysis."""
    if not values:
        return {"n": 0}
    ordered = sorted(values)

    def percentile(fraction: float) -> float:
        index = fraction * (len(ordered) - 1)
        lower = int(index)
        upper = min(lower + 1, len(ordered) - 1)
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)

    return {"n": len(values), "mean": statistics.mean(values),
            "median": statistics.median(values), "p10": percentile(0.1),
            "p90": percentile(0.9), "min": ordered[0], "max": ordered[-1]}


def audit(history_path: Path, dictionary_path: Path) -> dict:
    words = read_dictionary(dictionary_path)
    solver = BoggleSolver(words)
    rows, sections, incomplete = parse_history(history_path)
    duplicates = []
    count_mismatches = []
    exact_rows = []
    discrepancy_examples = []
    for row in rows:
        unique = set(row.words)
        if len(row.words) != len(unique):
            duplicates.append({"line": row.line, "section": row.section,
                               "kind": row.kind, "reported_count": row.reported_count,
                               "list_count": len(row.words), "unique_count": len(unique)})
        if row.reported_count != len(row.words):
            count_mismatches.append({"line": row.line,
                                     "reported_count": row.reported_count,
                                     "list_count": len(row.words)})
        if row.kind == "hyphen":
            continue
        board = [row.cells[start:start + 4] for start in range(0, 16, 4)]
        exact = set(solver.find_words(board))
        missing, extra = exact - unique, unique - exact
        exact_rows.append({"row": row, "missing": len(missing), "extra": len(extra),
                           "changed": exact != unique,
                           "exact_counts": {minimum: sum(len(w) >= minimum for w in exact)
                                            for minimum in (3, 4, 5)}})
        if (missing or extra) and len(discrepancy_examples) < 5:
            discrepancy_examples.append({"line": row.line, "kind": row.kind,
                                         "board": list(row.cells),
                                         "logged_unique_count": len(unique),
                                         "exact_count": len(exact),
                                         "missing_word_count": len(missing),
                                         "missing_examples": sorted(missing)[:12],
                                         "false_positive_examples": sorted(extra)[:12]})

    section_summaries = []
    for section_info in sections:
        section_rows = [row for row in rows if row.section == section_info["section"]]
        section_summaries.append({**section_info, "complete_rows": len(section_rows),
                                  "kinds": {kind: sum(row.kind == kind for row in section_rows)
                                            for kind in ("ordinary", "dot", "hyphen")}})

    groups = {}
    for kind in ("ordinary", "dot", "hyphen"):
        group_rows = [row for row in rows if row.kind == kind]
        recounted = [item for item in exact_rows if item["row"].kind == kind]
        group = {"boards": len(group_rows),
                 "reported_counts": distribution([row.reported_count for row in group_rows]),
                 "logged_unique_counts": distribution([len(set(row.words)) for row in group_rows]),
                 "rows_with_duplicates": sum(len(row.words) != len(set(row.words))
                                             for row in group_rows)}
        if recounted:
            group.update({"recounted_boards": len(recounted),
                          "incorrect_word_sets": sum(item["changed"] for item in recounted),
                          "missing_word_occurrences": sum(item["missing"] for item in recounted),
                          "false_positive_occurrences": sum(item["extra"] for item in recounted),
                          "exact_counts_by_minimum_letters": {
                              str(minimum): distribution([item["exact_counts"][minimum]
                                                         for item in recounted])
                              for minimum in (3, 4, 5)}})
        else:
            group["recount_note"] = (
                "Not recounted: legacy '-' consumed two endpoints and had source-pattern "
                "length restrictions that differ from the corrected solver's rules.")
        groups[kind] = group

    examples = []
    for name, previous_count, cells_text in README_EXAMPLES:
        cells = cells_text.split()
        exact = solver.find_words([cells[start:start + 4] for start in range(0, 16, 4)])
        example = {"name": name, "historical_claimed_count": previous_count,
                   "board": [cells[start:start + 4] for start in range(0, 16, 4)],
                   "correct_count": len(exact)}
        if len(exact) <= 20:
            example["words"] = exact
        examples.append(example)

    return {
        "inputs": {
            "history_file": history_path.name,
            "history_sha256": hashlib.sha256(history_path.read_bytes()).hexdigest(),
            "dictionary_file": dictionary_path.name,
            "dictionary_sha256": hashlib.sha256(dictionary_path.read_bytes()).hexdigest(),
            "dictionary_words_minimum_three_letters": len(words)},
        "rules": {"diagonal_adjacency": True, "tile_reuse": False,
                  "qu_tile": "two letters, one physical tile", "dot": "exactly one letter",
                  "minimum_letters": 3, "maximum_letters": "dictionary and board limits only",
                  "percentiles": "linear interpolation at p * (n - 1)"},
        "complete_rows": len(rows), "sections": section_summaries,
        "incomplete_rows": incomplete, "reported_count_mismatches": count_mismatches,
        "duplicate_rows": duplicates, "groups": groups,
        "recount_summary": {
            "boards": len(exact_rows),
            "incorrect_word_sets": sum(item["changed"] for item in exact_rows),
            "missing_word_occurrences": sum(item["missing"] for item in exact_rows),
            "false_positive_occurrences": sum(item["extra"] for item in exact_rows)},
        "discrepancy_examples": discrepancy_examples,
        "historical_readme_examples": examples,
        "limitations": [
            "These are unpaired historical samples, including only 22 completed dot boards.",
            "The old ordinary-prefix bug rejects exact dictionary words without longer extensions.",
            "The old eight-source-character cutoff also rejects valid long words.",
            "Hyphen log deduplication does not establish whether its word sets were complete.",
            "Historical claimed README counts are constants; the README may now be corrected.",
        ],
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "board_stats.txt")
    parser.add_argument("--dictionary", type=Path, default=DICTIONARY_PATH)
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "history_audit.json")
    args = parser.parse_args(argv)
    result = audit(args.input, args.dictionary)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    summary = result["recount_summary"]
    print(f"Recounted {summary['boards']} boards; {summary['incorrect_word_sets']} incorrect "
          f"historical word sets; {len(result['duplicate_rows'])} duplicate-bearing rows; "
          f"{len(result['incomplete_rows'])} incomplete rows.")
    for kind in ("ordinary", "dot"):
        group = result["groups"][kind]
        if "exact_counts_by_minimum_letters" in group:
            old = group["reported_counts"]["mean"]
            new = group["exact_counts_by_minimum_letters"]["3"]["mean"]
            print(f"{kind}: {group['boards']} boards, mean {old:.2f} logged -> {new:.2f} exact")
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
