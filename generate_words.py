"""Exact Boggle counts with a small regex tile grammar. Importing does no I/O."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
import random
import re
import statistics
from typing import Iterable, Sequence

DICTIONARY_PATH = Path(__file__).with_name("scrabble_official_enable1.txt")
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
REGEX_CHARS = ["-", ".", "*", "+", "?"]
STANDARD_DIES = [
    list("AAEEGN"), list("ABBJOO"), list("ACHOPS"), list("AFFKPS"),
    list("AOOTTW"), list("CIMOTU"), list("DEILRX"), list("DELRVY"),
    list("DISTTY"), list("EEGHNW"), list("EEINSU"), list("EHRTVW"),
    list("EIOSST"), list("ELRTTY"), ["H", "I", "M", "N", "U", "Qu"],
    list("HLNNRZ"),
]
ALTERNATE_DIES = [die[:] for die in STANDARD_DIES]
ALTERNATE_DIES[0][0] = "."

# The printable dice in dice/: each special face replaces one copy of E or T,
# the two most frequent faces in STANDARD_DIES (11 and 9 of 96), on four
# different dice that each keep another copy. Values: zero-based die, removed face.
PRINTED_FACES = {"[AE]": (0, "E"), "[RST]": (4, "T"), "+": (10, "E"), "*": (8, "T")}


def with_printed_faces(dice: Sequence[Sequence[str]] = STANDARD_DIES,
                       faces: dict[str, tuple[int, str]] = PRINTED_FACES,
                       ) -> list[list[str]]:
    """Copy the dice, replacing the first listed copy of each removed face."""
    result = [list(die) for die in dice]
    for special, (index, removed) in faces.items():
        result[index][result[index].index(removed)] = special
    return result


PRINTED_DIES = with_printed_faces()


def read_dictionary(dictionaryname: str | Path = DICTIONARY_PATH,
                    min_word_length: int = 3) -> set[str]:
    """Read unique ASCII words, normalized to lower case, without printing."""
    with open(dictionaryname, encoding="utf-8") as stream:
        return {word for line in stream
                if (word := line.strip().lower()) and len(word) >= min_word_length
                and word.isascii() and word.isalpha()}


@dataclass(frozen=True)
class _Atom:
    text: str
    literal: bool = True
    minimum: int = 1
    maximum: int | None = 1
    quantified: bool = False


def _class_letters(body: str) -> str:
    letters: set[str] = set()
    i = 0
    while i < len(body):
        start = body[i]
        if start not in ALPHABET:
            raise ValueError(f"Invalid character class: [{body}]")
        if i + 1 < len(body) and body[i + 1] == "-":
            if i + 2 >= len(body) or body[i + 2] not in ALPHABET:
                raise ValueError(f"Invalid character class: [{body}]")
            end = body[i + 2]
            if start > end:
                raise ValueError(f"Descending character class: [{body}]")
            letters.update(chr(c) for c in range(ord(start), ord(end) + 1))
            i += 3
        else:
            letters.add(start)
            i += 1
    if not letters:
        raise ValueError("Empty character class")
    return "".join(sorted(letters))


def _quantify(atom: _Atom, quantifier: str) -> _Atom:
    bounds = {"?": (0, 1), "*": (0, None), "+": (1, None)}
    if quantifier in bounds:
        minimum, maximum = bounds[quantifier]
    else:
        parts = quantifier[1:-1].split(",")
        minimum = int(parts[0])
        maximum = minimum if len(parts) == 1 else (int(parts[1]) if parts[1] else None)
        if maximum is not None and maximum < minimum:
            raise ValueError(f"Descending repetition bounds: {quantifier}")
    return replace(atom, minimum=minimum, maximum=maximum, quantified=True)


@lru_cache(maxsize=1024)
def _parse_tile(tile: str) -> _Atom | str:
    if not isinstance(tile, str) or not tile:
        raise ValueError("Tiles must be nonempty strings")
    tile = tile.lower()
    if tile in ("-", "?", "*", "+"):
        return tile
    if tile.isascii() and tile.isalpha():
        return _Atom(tile)
    match = re.fullmatch(r"(\.|\[[a-z-]+\])(\?|\*|\+|\{\d+(?:,\d*)?\})?", tile)
    if not match:
        raise ValueError(f"Unsupported tile: {tile!r}")
    base, quantifier = match.groups()
    text = ALPHABET if base == "." else _class_letters(base[1:-1])
    atom = _Atom(text, literal=False)
    return _quantify(atom, quantifier) if quantifier else atom


def generate_boggleboard(dies: Sequence[Sequence[str]],
                         rng: random.Random | None = None) -> list[list[str]]:
    """Roll and shuffle sixteen six-sided dice, using an optional local RNG."""
    if len(dies) != 16 or any(len(die) != 6 for die in dies):
        raise ValueError("A board requires sixteen six-sided dice")
    rng = rng if rng is not None else random
    locations = list(range(16))
    rng.shuffle(locations)
    values = [rng.choice(dies[i]) for i in locations]
    return [values[start:start + 4] for start in range(0, 16, 4)]


def print_board(letter_matrix: Sequence[Sequence[str]]) -> None:
    for row in letter_matrix:
        print("\t".join(row))


class BoggleSolver:
    """Reusable trie. Adjacent cells include diagonals; cells cannot be reused.

    Qu is one physical tile and two letters. Dot/classes consume one letter.
    Postfix operators modify the preceding atom; infix '-' combines two literal
    one-letter endpoints. Invalid operator paths are skipped. Repetition emits
    letters within an atom, without revisiting physical cells.
    """

    def __init__(self, words: Iterable[str] | None = None):
        if words is None:
            words = read_dictionary()
        self.words = frozenset(word for raw in words
                               if (word := raw.strip().lower())
                               and word.isascii() and word.isalpha())
        self.children: list[dict[str, int]] = [{}]
        self.terminals: list[str | None] = [None]
        self.max_word_length = max(map(len, self.words), default=0)
        for word in sorted(self.words):
            node = 0
            for letter in word:
                child = self.children[node].get(letter)
                if child is None:
                    child = len(self.children)
                    self.children[node][letter] = child
                    self.children.append({})
                    self.terminals.append(None)
                node = child
            self.terminals[node] = word

    def _advance(self, node: int, atom: _Atom) -> tuple[int, ...]:
        children = self.children
        current = (node,)
        results = [node] if atom.minimum == 0 else []
        limit = self.max_word_length if atom.maximum is None else min(
            atom.maximum, self.max_word_length)
        # Each repetition consumes at least one letter: the trie bounds '*'/'+' .
        for count in range(1, limit + 1):
            following = []
            if atom.literal:
                for start in current:
                    end = start
                    for letter in atom.text:
                        end = children[end].get(letter)
                        if end is None:
                            break
                    if end is not None:
                        following.append(end)
            else:
                for start in current:
                    following.extend(child for letter, child in children[start].items()
                                     if letter in atom.text)
            current = tuple(following)
            if not current:
                break
            if count >= atom.minimum:
                results.extend(current)
        return tuple(results)

    def find_words(self, board: Sequence[Sequence[str]], *,
                   min_word_length: int = 3, min_tiles: int = 1,
                   min_literal_tiles: int = 0,
                   max_special_tiles: int | None = None) -> list[str]:
        """Count output letters; apply physical-cell constraints to EACH path.

        min_literal_tiles counts visited alphabetic faces (Qu counts as one).
        max_special_tiles=0 blocks symbol faces, isolating wildcard-required words.
        """
        if min_word_length < 1 or min_tiles < 1 or min_literal_tiles < 0:
            raise ValueError("Word/tile minima must be positive; literal minimum nonnegative")
        if max_special_tiles is not None and max_special_tiles < 0:
            raise ValueError("max_special_tiles must be nonnegative")
        if not board or not board[0] or any(len(row) != len(board[0]) for row in board):
            raise ValueError("Board must be a nonempty rectangle")
        height, width = len(board), len(board[0])
        faces = [tile for row in board for tile in row]
        atoms = [_parse_tile(tile) for tile in faces]
        special = [not (face.isascii() and face.isalpha()) for face in faces]
        neighbors = [tuple(rr * width + cc
                           for rr in range(max(0, r - 1), min(height, r + 2))
                           for cc in range(max(0, c - 1), min(width, c + 2))
                           if (rr, cc) != (r, c))
                     for r in range(height) for c in range(width)]
        found: set[str] = set()
        children, terminals = self.children, self.terminals
        cache: dict[tuple[int, _Atom], tuple[int, ...]] = {}

        def advance(node: int, atom: _Atom) -> tuple[int, ...]:
            key = (node, atom)
            if key not in cache:
                cache[key] = self._advance(node, atom)
            return cache[key]

        def accept(node: int, depth: int, literals: int) -> None:
            word = terminals[node]
            if (word is not None and len(word) >= min_word_length
                    and depth >= min_tiles and literals >= min_literal_tiles):
                found.add(word)

        def plain_dfs(cell: int, node: int, used: int, depth: int,
                      literals: int, symbols: int) -> None:
            flag = 1 << cell
            if used & flag:
                return
            symbols += special[cell]
            if max_special_tiles is not None and symbols > max_special_tiles:
                return
            atom = atoms[cell]
            if atom.literal and not atom.quantified:
                end = node
                for letter in atom.text:
                    end = children[end].get(letter)
                    if end is None:
                        return
                ends = (end,)
            elif not atom.quantified:
                ends = tuple(child for letter, child in children[node].items()
                             if letter in atom.text)
            else:
                ends = advance(node, atom)
            used |= flag
            depth += 1
            literals += not special[cell]
            for end in ends:
                accept(end, depth, literals)
                if children[end] or has_nullable:
                    for neighbor in neighbors[cell]:
                        plain_dfs(neighbor, end, used, depth, literals, symbols)

        def operator_dfs(cell: int, node: int, pending: _Atom | None,
                         waiting_range: bool, used: int, depth: int,
                         literals: int, symbols: int) -> None:
            flag = 1 << cell
            if used & flag:
                return
            symbols += special[cell]
            if max_special_tiles is not None and symbols > max_special_tiles:
                return
            token = atoms[cell]
            used |= flag
            depth += 1
            literals += not special[cell]
            if token == "-":
                if (pending is None or waiting_range or not pending.literal
                        or pending.quantified or len(pending.text) != 1):
                    return
                states = ((node, pending, True),)
            elif isinstance(token, str):
                if pending is None or waiting_range or pending.quantified:
                    return
                states = ((node, _quantify(pending, token), False),)
            elif waiting_range:
                if (not token.literal or token.quantified or len(token.text) != 1
                        or pending.text > token.text):
                    return
                text = ALPHABET[ord(pending.text) - ord('a'):ord(token.text) - ord('a') + 1]
                states = ((node, _Atom(text, literal=False), False),)
            else:
                prefixes = (node,) if pending is None else advance(node, pending)
                states = tuple((prefix, token, False) for prefix in prefixes)
            for prefix, new_pending, waiting in states:
                if not waiting:
                    for end in advance(prefix, new_pending):
                        accept(end, depth, literals)
                # A later '-' changes the last atom; '?'/'*' may remove it.
                # Defer that atom so prefix pruning never loses valid paths.
                for neighbor in neighbors[cell]:
                    operator_dfs(neighbor, prefix, new_pending, waiting, used,
                                 depth, literals, symbols)

        has_operators = any(isinstance(atom, str) for atom in atoms)
        has_nullable = any(isinstance(atom, _Atom) and atom.minimum == 0 for atom in atoms)
        for cell in range(len(faces)):
            if has_operators:
                operator_dfs(cell, 0, None, False, 0, 0, 0, 0)
            else:
                plain_dfs(cell, 0, 0, 0, 0, 0)
        return sorted(found)


@lru_cache(maxsize=1)
def _default_solver() -> BoggleSolver:
    return BoggleSolver()


def find_words(letter_matrix: Sequence[Sequence[str]], **kwargs) -> list[str]:
    return _default_solver().find_words(letter_matrix, **kwargs)


def board_stats(dies=STANDARD_DIES, *, samples: int = 100, seed: int = 0,
                solver: BoggleSolver | None = None) -> list[int]:
    """Return a finite sample; never append to historical result files."""
    if samples < 1:
        raise ValueError("samples must be positive")
    solver = solver if solver is not None else _default_solver()
    rng = random.Random(seed)
    return [len(solver.find_words(generate_boggleboard(dies, rng)))
            for _ in range(samples)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boards", type=int, default=100)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--dice", choices=("standard", "alternate", "printed"),
                        default="standard",
                        help="printed is the four-die set in dice/; alternate is the legacy dot face")
    parser.add_argument("--dictionary", type=Path, default=DICTIONARY_PATH)
    args = parser.parse_args()
    if args.boards < 1:
        parser.error("--boards must be positive")
    solver = BoggleSolver(read_dictionary(args.dictionary))
    dice = {"standard": STANDARD_DIES, "alternate": ALTERNATE_DIES,
            "printed": PRINTED_DIES}[args.dice]
    counts = board_stats(dice, samples=args.boards, seed=args.seed, solver=solver)
    print(f"{args.boards} boards; seed={args.seed}; dice={args.dice}; dictionary={len(solver.words)} words")
    print(f"mean={statistics.mean(counts):.2f}; median={statistics.median(counts):g}; "
          f"sd={statistics.pstdev(counts):.2f}; min={min(counts)}; max={max(counts)}")


if __name__ == "__main__":
    main()
