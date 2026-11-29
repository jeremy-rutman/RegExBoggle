"""Regression tests and an independent exhaustive oracle for small boards.

The oracle enumerates physical paths first, then uses Python's regex engine. It
does not depend on the solver's trie or its incremental pattern interpreter.
Run with ``python3 -m unittest -v``.
"""

from collections import Counter
import contextlib
import io
import itertools
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import unittest

from generate_words import (BoggleSolver, PRINTED_DIES, PRINTED_FACES, STANDARD_DIES,
                            generate_boggleboard, read_dictionary)


def path_pattern(tiles):
    """Translate a complete path independently; None means invalid syntax."""
    atoms = []  # regex text, unquantified single literal (if any), quantified
    index = 0
    while index < len(tiles):
        tile = tiles[index].lower()
        if tile == "-":
            if not atoms or atoms[-1][1] is None or atoms[-1][2]:
                return None
            index += 1
            if index == len(tiles) or not re.fullmatch("[a-z]", tiles[index].lower()):
                return None
            start, end = atoms[-1][1], tiles[index].lower()
            if start > end:
                return None
            atoms[-1] = (f"[{start}-{end}]", None, False)
        elif tile in {"?", "*", "+"}:
            if not atoms or atoms[-1][2]:
                return None
            text, _, _ = atoms[-1]
            atoms[-1] = (f"(?:{text}){tile}", None, True)
        elif re.fullmatch("[a-z]+", tile):
            atoms.append((re.escape(tile), tile if len(tile) == 1 else None, False))
        elif tile == ".":
            atoms.append(("[a-z]", None, False))
        elif tile in {".*", ".+", ".{1,2}"}:
            atoms.append(("[a-z]" + tile[1:], None, True))
        elif re.fullmatch(r"\[(?:[a-z]|[a-z]-[a-z])+\]", tile):
            try:
                re.compile(tile)
            except re.error:
                return None
            atoms.append((tile, None, False))
        else:
            return None
        index += 1
    return "".join(atom[0] for atom in atoms)


def brute_force_words(board, words, *, min_word_length=3, min_tiles=1,
                      min_literal_tiles=0, max_special_tiles=None):
    """Enumerate every non-reusing king-move path, then fullmatch each word."""
    height, width = len(board), len(board[0])
    found = set()
    normalized = {word.strip().lower() for word in words}

    def walk(row, column, used, tiles):
        used = used | {(row, column)}
        tiles = tiles + [board[row][column]]
        literals = sum(bool(re.fullmatch("[a-zA-Z]+", tile)) for tile in tiles)
        specials = len(tiles) - literals
        if max_special_tiles is not None and specials > max_special_tiles:
            return
        if len(tiles) >= min_tiles and literals >= min_literal_tiles:
            pattern = path_pattern(tiles)
            if pattern is not None:
                regex = re.compile(pattern)
                found.update(word for word in normalized
                             if len(word) >= min_word_length and regex.fullmatch(word))
        for next_row in range(max(0, row - 1), min(height, row + 2)):
            for next_column in range(max(0, column - 1), min(width, column + 2)):
                if (next_row, next_column) not in used:
                    walk(next_row, next_column, used, tiles)

    for row in range(height):
        for column in range(width):
            walk(row, column, set(), [])
    return sorted(found)


class SolverRegressionTests(unittest.TestCase):
    def solve(self, board, words, **rules):
        return BoggleSolver(words).find_words(board, **rules)

    def test_dictionary_leaf_is_a_word(self):
        self.assertEqual(self.solve([["C", "A", "T"]], {"cat"}), ["cat"])

    def test_words_longer_than_eight_letters(self):
        self.assertEqual(self.solve([list("ABCDEFGHI")], {"abcdefghi"}), ["abcdefghi"])

    def test_case_and_duplicates(self):
        self.assertEqual(self.solve([["c", "A", "t"], ["C", "a", "T"]],
                                    ["CAT", "cat", "Cat"]), ["cat"])

    def test_diagonals_and_rectangular_boards(self):
        self.assertEqual(self.solve([["C", "X"], ["X", "A"], ["X", "T"]], {"cat"}),
                         ["cat"])

    def test_no_jumping(self):
        self.assertEqual(self.solve([["C", "X", "A", "T"]], {"cat"}), [])

    def test_no_tile_reuse(self):
        self.assertEqual(self.solve([["A", "B"]], {"aba"}), [])

    def test_qu_is_one_tile_two_letters(self):
        self.assertEqual(self.solve([["Qu", "A"]], {"qua", "quat"}), ["qua"])
        self.assertEqual(self.solve([["Qu", "A"]], {"qua"}, min_tiles=3), [])

    def test_dot_is_exactly_one_letter(self):
        self.assertEqual(self.solve([["C", ".", "T"]], {"cat", "cot", "cut", "coat"}),
                         ["cat", "cot", "cut"])

    def test_dot_q_does_not_imply_qu(self):
        self.assertEqual(self.solve([[".", "A", "T"]], {"qat", "cat", "quat"}),
                         ["cat", "qat"])

    def test_character_classes(self):
        words = {"cat", "cot", "cut", "cbt", "czt"}
        self.assertEqual(self.solve([["C", "[aeiou]", "T"]], words),
                         ["cat", "cot", "cut"])
        self.assertEqual(self.solve([["C", "[a-c]", "T"]], words), ["cat", "cbt"])

    def test_range_can_rewrite_an_impossible_literal_prefix(self):
        self.assertEqual(self.solve([["M", "A", "-", "Z", "T"]], {"met"}), ["met"])

    def test_multiple_infix_ranges(self):
        board = [["A", "-", "C", "T", "A", "-", "C"]]
        self.assertEqual(self.solve(board, {"ata", "btc", "ctb", "ztd"}),
                         ["ata", "btc", "ctb"])

    def test_trailing_range_is_not_a_complete_pattern(self):
        self.assertEqual(self.solve([["C", "A", "T", "-"]], {"cat"}, min_tiles=4), [])

    def test_descending_range_is_invalid(self):
        self.assertEqual(self.solve([["M", "Z", "-", "A", "T"]], {"met"}), [])

    def test_digraph_is_not_a_range_endpoint(self):
        self.assertEqual(self.solve([["A", "-", "Qu", "T"]], {"aqut"}, min_tiles=4), [])

    def test_postfix_star_can_remove_an_impossible_prefix(self):
        board = [["A", "*", "C", "A", "T"]]
        self.assertEqual(self.solve(board, {"cat"}, min_tiles=5), ["cat"])

    def test_postfix_repetitions(self):
        words = {"cat", "caat", "caaat", "coat"}
        self.assertEqual(self.solve([["C", "A", "+", "T"]], words, min_tiles=4),
                         ["caaat", "caat", "cat"])
        self.assertEqual(self.solve([["C", "A", "*", "R", "T"]],
                                    {"crt", "cart", "caart"}, min_tiles=5),
                         ["caart", "cart", "crt"])

    def test_optional_atom(self):
        self.assertEqual(self.solve([["C", "A", "?", "R", "T"]],
                                    {"crt", "cart", "caart"}, min_tiles=5), ["cart", "crt"])

    def test_qu_quantifier_repeats_the_entire_tile(self):
        self.assertEqual(self.solve([["Qu", "+", "A"]],
                                    {"qua", "ququa", "quuua"}, min_tiles=3),
                         ["qua", "ququa"])

    def test_leading_or_chained_quantifiers_are_invalid(self):
        self.assertEqual(self.solve([["*", "C", "A", "T"]], {"cat"}, min_tiles=4), [])
        self.assertEqual(self.solve([["C", "A", "*", "?", "T"]],
                                    {"cat", "caat"}, min_tiles=5), [])

    def test_unbounded_sequence_matches_whole_dictionary_on_one_tile(self):
        for tile in (".*", ".+"):
            with self.subTest(tile=tile):
                self.assertEqual(self.solve([[tile]], {"cat", "dog", "quack"}),
                                 ["cat", "dog", "quack"])

    def test_bounded_sequence(self):
        self.assertEqual(self.solve([[".{1,2}", "T"]], {"cat", "coat", "bat", "qat"}),
                         ["bat", "cat", "qat"])

    def test_nullable_face_can_extend_a_terminal_trie_node(self):
        for tile in (".?", ".{0}", "[ab]?"):
            with self.subTest(tile=tile):
                self.assertEqual(self.solve([["C", "A", "T", tile]],
                                            {"cat"}, min_tiles=4), ["cat"])

    def test_dot_and_range_can_be_quantified(self):
        self.assertEqual(self.solve([["C", ".", "*", "T"]],
                                    {"cat", "coat", "czzzt"}, min_tiles=4),
                         ["cat", "coat", "czzzt"])
        self.assertEqual(self.solve([["M", "A", "-", "C", "+", "T"]],
                                    {"mat", "mbct", "mccct", "mdt"}, min_tiles=6),
                         ["mat", "mbct", "mccct"])

    def test_rule_filters(self):
        board = [["C", ".", "T"]]
        self.assertEqual(self.solve(board, {"cat"}, max_special_tiles=0), [])
        self.assertEqual(self.solve(board, {"cat"}, max_special_tiles=1), ["cat"])
        self.assertEqual(self.solve(board, {"cat"}, min_literal_tiles=3), [])
        self.assertEqual(self.solve(board, {"cat"}, min_literal_tiles=2), ["cat"])
        self.assertEqual(self.solve(board, {"cat"}, min_word_length=4), [])
        double = [["C", ".", ".", "T"]]
        self.assertEqual(self.solve(double, {"coat"}, min_tiles=4, max_special_tiles=1), [])
        self.assertEqual(self.solve(double, {"coat"}, min_tiles=4, max_special_tiles=2), ["coat"])

    def test_range_filters_count_physical_tiles(self):
        board = [["M", "A", "-", "Z", "T"]]
        self.assertEqual(self.solve(board, {"met"}, min_tiles=5, min_literal_tiles=4,
                                    max_special_tiles=1), ["met"])
        self.assertEqual(self.solve(board, {"met"}, max_special_tiles=0), [])

    def test_solver_does_not_mutate_board(self):
        board = [["C", ".", "T"]]
        original = [row[:] for row in board]
        solver = BoggleSolver({"cat"})
        self.assertEqual(solver.find_words(board), solver.find_words(board))
        self.assertEqual(board, original)


class ExhaustiveOracleTests(unittest.TestCase):
    def test_random_small_boards_against_independent_fullmatch_oracle(self):
        rng = random.Random(50619)
        vocabulary = ["".join(letters) for length in range(3, 6)
                      for letters in itertools.product("abc", repeat=length)]
        words = set(rng.sample(vocabulary, 70)) | {"abc", "cba", "aaa", "bbb", "ccc"}
        solver = BoggleSolver(words)
        families = [
            ["A", "b", "C", ".", "[ab]", "[a-c]"],
            ["A", "B", "C", "-", ".", "[ab]"],
            ["A", "B", "C", "?", "*", "+"],
            ["A", "B", "C", ".{1,2}", ".+", ".*"],
        ]
        for family_number, faces in enumerate(families):
            for sample in range(4):
                board = [[rng.choice(faces) for _ in range(3)] for _ in range(2)]
                rules = ({}, {"min_tiles": 3}, {"min_literal_tiles": 2},
                         {"max_special_tiles": 1})[sample]
                with self.subTest(family=family_number, sample=sample, board=board, rules=rules):
                    self.assertEqual(solver.find_words(board, **rules),
                                     brute_force_words(board, words, **rules))

    def test_interacting_operators_against_oracle(self):
        words = {"".join(letters) for length in range(3, 5)
                 for letters in itertools.product("abc", repeat=length)}
        solver = BoggleSolver(words)
        boards = [
            [["A", "-", "C"], ["*", ".", "B"]],
            [["[ab]", "?", "C"], ["A", "+", "B"]],
            [["Qu", "*", "A"], ["B", ".", "C"]],
        ]
        for board in boards:
            for rules in ({}, {"min_tiles": 4, "max_special_tiles": 2}):
                with self.subTest(board=board, rules=rules):
                    self.assertEqual(solver.find_words(board, **rules),
                                     brute_force_words(board, words, **rules))


class DictionaryAndGenerationTests(unittest.TestCase):
    def test_dictionary_path_does_not_depend_on_working_directory(self):
        old_directory = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                with contextlib.redirect_stdout(io.StringIO()) as captured:
                    words = read_dictionary()
            finally:
                os.chdir(old_directory)
        self.assertIn("cat", words)
        self.assertNotIn("aa", words)
        self.assertEqual(captured.getvalue(), "")

    def test_seeded_generation_is_repeatable(self):
        self.assertEqual(generate_boggleboard(STANDARD_DIES, rng=random.Random(7)),
                         generate_boggleboard(STANDARD_DIES, rng=random.Random(7)))

    def test_generation_rolls_each_die_once(self):
        dice = [[chr(ord("A") + index)] * 6 for index in range(16)]
        board = generate_boggleboard(dice, rng=random.Random(12))
        self.assertEqual(len(board), 4)
        self.assertTrue(all(len(row) == 4 for row in board))
        self.assertEqual(sorted(tile for row in board for tile in row),
                         [chr(ord("A") + index) for index in range(16)])

    def test_invalid_dice_raise_clear_error(self):
        with self.assertRaises(ValueError):
            generate_boggleboard(STANDARD_DIES[:-1])
        bad = [list(die) for die in STANDARD_DIES]
        bad[0] = ["A"] * 5
        with self.assertRaises(ValueError):
            generate_boggleboard(bad)

    def test_invalid_board_faces_raise_clear_error(self):
        solver = BoggleSolver({"cat"})
        for board in ([["C", "", "T"]], [["C", "(", "T"]], [["C"], ["A", "T"]]):
            with self.subTest(board=board), self.assertRaises(ValueError):
                solver.find_words(board)

    def test_import_is_silent_and_terminates(self):
        directory = str(Path(__file__).resolve().parent)
        result = subprocess.run([sys.executable, "-c", "import generate_words"],
                                cwd=directory, capture_output=True, text=True,
                                timeout=10, check=True)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")


class PrintedDiceTests(unittest.TestCase):
    """The physical dice in dice/ replace E or T, each on a different die."""

    def test_each_special_face_replaces_a_most_frequent_letter_once(self):
        self.assertEqual(set(PRINTED_FACES), {"[AE]", "[RST]", "+", "*"})
        self.assertEqual(len({index for index, _ in PRINTED_FACES.values()}), 4)
        frequencies = Counter(face for die in STANDARD_DIES for face in die)
        most_frequent = {face for face, _ in frequencies.most_common(2)}
        self.assertEqual(most_frequent, {"E", "T"})
        changed = 0
        for index, (original, printed) in enumerate(zip(STANDARD_DIES, PRINTED_DIES)):
            differences = [(old, new) for old, new in zip(original, printed) if old != new]
            if not differences:
                continue
            changed += 1
            self.assertEqual(len(differences), 1)
            removed, special = differences[0]
            self.assertEqual(PRINTED_FACES[special], (index, removed))
            self.assertIn(removed, most_frequent)
            self.assertIn(removed, printed, "the die keeps another copy of the letter")
        self.assertEqual(changed, 4)
        self.assertIsNot(PRINTED_DIES[0], STANDARD_DIES[0])

    def test_printed_faces_are_valid_solver_tiles(self):
        solver = BoggleSolver({"cat", "caat", "crt", "cart", "sat", "eat"})
        self.assertEqual(solver.find_words([["C", "[AE]", "T"]]), ["cat"])
        self.assertEqual(solver.find_words([["[RST]", "A", "T"]]), ["sat"])
        self.assertEqual(solver.find_words([["C", "A", "+", "T"]], min_tiles=4),
                         ["caat", "cat"])
        self.assertEqual(solver.find_words([["C", "A", "*", "T"]], min_tiles=4),
                         ["caat", "cat"])
        board = generate_boggleboard(PRINTED_DIES, rng=random.Random(3))
        solver.find_words(board)  # No face of the printed set is rejected.

    def test_openscad_source_matches_the_python_table(self):
        source = (Path(__file__).resolve().parent / "dice" / "regex_dice.scad").read_text()
        rows = re.findall(r'^\s*\["([^"]+)",\s*(\d+),\s*"([A-Za-z]+)",\s*\[([^\]]*)\]\],',
                          source, re.MULTILINE)
        table = {special: (int(number) - 1, removed, re.findall(r'"([A-Za-z]+)"', faces))
                 for special, number, removed, faces in rows}
        self.assertEqual(set(table), set(PRINTED_FACES))
        for special, (index, removed) in PRINTED_FACES.items():
            scad_index, scad_removed, remaining = table[special]
            self.assertEqual((scad_index, scad_removed), (index, removed), special)
            expected = list(STANDARD_DIES[index])
            expected.remove(removed)
            self.assertEqual(remaining, expected, special)


if __name__ == "__main__":
    unittest.main()
