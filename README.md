# RegExBoggle

An exact solver and reproducible experiments for choosing wildcard rules for
4×4 Boggle. The objective is a useful increase in possible words without
overwhelming the ordinary board. Counts measure distinct expanded dictionary
words, regardless of how many paths or regexes produce them. The bundled
ENABLE1 list contains 172,727 words of three or more letters; many are obscure.
These results assume players find and score individual words. Scoring every
expansion of a submitted regex would require a separate balance study.

Start playtests with **one restricted character-class tile**, such as `[ae]` or
`[rst]`, on an otherwise ordinary board. Each visit chooses exactly one member
of the printed set. Keep the ordinary three-letter minimum, diagonal movement,
and prohibition on reusing a square. The experiment measures these two specific
classes; other sets need their own measurements. A single postfix `+`, on a
board with only literal letters otherwise, is another candidate for an advanced
variant. Recommendations remain provisional until timed human playtests.

Printable 16 mm Boggle-style replacement dice with `[AE]`, `[RST]`, postfix
`+`, and postfix `*` faces, editable CAD source, and a six-face preview are in
[dice/](dice/README.md). Each special face replaces one `E` or one `T`, the
two most frequent faces in the standard set, on four different dice (1, 5,
11, and 9) that each keep another copy of that letter. The wildcard letters
are uppercase in the same bold font as the ordinary letters; the solver
treats uppercase and lowercase identically. Over 1,000 paired rolls the full
four-die set raises the mean from 98.9 to 124.1 words (1.25×). About half
the rolls show no special face and are unchanged, while the 124 rolls showing
two or more special faces average 195.8 words. The tables below measure
guaranteed tiles, not that physical set; `dice/README.md` has the breakdown.

Do not start with unrestricted `.`, multiple dots, variable-length wildcard
faces, or the legacy infix `-`. In particular, distinguish postfix `*` (repeat
the previous atom zero or more times) from `.*` (an arbitrary string). The latter
can match the entire dictionary on one tile under letter-count-only rules.
Likewise, separate `.` then `*` tiles can form `.*`. Never combine these merely
because each was tested separately on an otherwise literal board.

The 2026-11-28 experiment uses 1,000 paired standard-dice boards, seed
`20261128`. Within each board, every variant replaces the same first position
or the first two/three positions of a uniformly shuffled position list. Thus
the comparison controls for the base board and replacement location. A
replacement also removes the original face; a dot matches a single letter and
cannot replace the two letters of `Qu` at once. The physical-face variant
instead changes one A face on one die and replays the identical roll.

| Rule | Mean 3+ | Median | P90 | Vs ordinary | Mean 4+ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ordinary Boggle | 98.7 | 91.0 | 164.0 | 1.00× | 62.5 |
| One dot face on one die (mixture) | 166.6 | 103.0 | 391.1 | 1.69× | 112.0 |
| One guaranteed `.` | 522.5 | 459.0 | 909.5 | 5.29× | 369.9 |
| Two guaranteed dots | 1,911.2 | 1,628.0 | 3,676.2 | 19.37× | 1,551.7 |
| Three guaranteed dots | 5,593.6 | 4,630.5 | 11,002.1 | 56.68× | 4,991.8 |
| One `[aeiou]` | 199.4 | 174.0 | 346.0 | 2.02× | 134.6 |
| Two `[aeiou]` | 297.2 | 257.0 | 528.2 | 3.01× | 212.9 |
| One `[ae]` | 138.7 | 127.0 | 226.1 | 1.41× | 91.4 |
| One `[rst]` | 162.1 | 147.0 | 269.1 | 1.64× | 114.7 |
| One postfix `?` | 150.0 | 137.0 | 260.0 | 1.52× | 99.9 |
| One postfix `*` | 159.2 | 144.0 | 274.1 | 1.61× | 106.9 |
| One postfix `+` | 116.8 | 104.5 | 201.0 | 1.18× | 76.1 |
| One infix `-` | 503.6 | 450.0 | 899.2 | 5.10× | 352.8 |
| One `.{1,2}` | 1,793.8 | 1,656.5 | 2,972.3 | 18.18× | 1,380.6 |
| One dot, require 3 literal tiles | 399.6 | 340.0 | 719.0 | 4.05× | 369.6 |

![Word-count distributions, with p10/p90 whiskers](results/word_count_comparison.png)

The multiplier is the ratio of mean word counts, not the mean of individual
board ratios. P90 is the count at the 90th percentile, showing the richer tail
of the distribution. Full results include confidence intervals for Monte Carlo
means and paired differences, P10/P95/max, wildcard-required word shares,
new/lost words relative to the original board, and possible score totals.
The four-letter results filter the same expanded words by length.

One `[ae]` tile adds an average of 40.0 words over the paired ordinary board
(95% Monte Carlo interval: 37.3–42.7); `[rst]` adds 63.4 (59.9–66.9). These give
a measured, moderate starting point. A single literal-only postfix `+` adds
18.1 words (15.8–20.5). Isolated `?` and `*` are also plausible advanced
options, at 1.52× and 1.61× ordinary counts, provided their preceding atoms
are literal. These experiments do **not** establish the balance of mixed
special tiles. A vowel-only class is stronger than the small classes: one
approximately doubles the mean, while two triple it.

A guaranteed dot increases the mean 5.29×, and two increase it 19.37×. The
effect is strongly nonlinear. One dot puts 57.1% of boards above 400 words;
none of the 1,000 ordinary boards exceeds 300. The infix range is similarly
powerful (5.10×), despite consuming three cells to emit one character. Even
allowing a wildcard to emit **one or two** arbitrary letters, `.{1,2}`, gives
18.18× ordinary counts. Restricting sequence length alone is insufficient for
a modest variant.

A four-letter minimum lowers the one-dot mean from 522.5 to 369.9, but ordinary
four-letter counts fall to 62.5: the relative advantage rises to **5.91×**.
Requiring three physical literal tiles on every accepted path still leaves a
399.6-word mean (4.05× the ordinary three-letter baseline). This particular
constraint also excludes ordinary two-cell `Qu → A` words such as `qua`; it
is not identical to a four-letter minimum.

Placement matters. One-dot means are 282.8 in corners, 482.6 on other edges,
and 787.5 in the central four squares. Their paired additions over the
corresponding ordinary boards average 186.3, 382.5, and 689.7 words. A
corner-only dot could be a stronger variant to investigate, but it still
produces substantially more words than the recommended small classes. The
combination of corner placement and additional restrictions was not tested.

Changing one physical face on one die to a dot gives a seemingly modest
overall mean of 166.6. However, it appears on only 176 of the 1,000 rolls.
Those affected rounds average **495.1 words**, versus 109.3 on their matched
ordinary boards (4.53×); the other 824 rounds are unchanged. A low average
across all rolls therefore hides occasional very rich rounds. The guaranteed
replacement experiment and this physical-die experiment answer different
design questions; test the exact dice configuration before manufacturing it.

Word count is a measure of opportunity, not a validated measure of human
difficulty. A class that adds uncommon words can feel different from one that
adds the same number of familiar words. The next step is short timed games
with the same players and dictionary: compare words found, scoring rate, and
how often a wildcard supplies the answer. Use the measured board counts to
reject unusually rich boards if consistency is important. A desired increase
of, for example, 1.5–2 times the ordinary opportunity is a design choice, not a
scientific playability threshold. Equal totals also need not mean equal
difficulty if one regex exposes a large family of similar words at once.

The original implementation had errors that materially changed the counts:

- It required a strictly longer dictionary continuation before accepting a
  literal word, so it discarded valid dictionary leaves, including plurals.
- It silently rejected source patterns longer than eight characters.
- It pruned literal prefixes before later operators could change/remove the
  preceding atom, and corrupted indices when translating multiple ranges.
- Leading or repeated `*` could crash the regex compiler. Operator semantics
  and the distinction between source length and expanded word length were
  unclear.
- Importing the module started an infinite simulation, paths depended on the
  working directory, and traversal assumed a 4×4 board throughout.

The replacement uses a dictionary trie, retains terminal words, has no artificial
eight-letter cap, defers atoms that a later operator can change, validates tile
syntax, and returns sorted unique words. Importing performs no I/O; dictionary
loading is lazy and the bundled path is relative to the module. Geometry can be
any nonempty rectangle; the supplied physical dice still generate 4×4 boards.
The solver and experiment runner require only Python 3.10+ and its standard
library. NumPy is no longer required.

Recounting the original `board_stats.txt` finds 250 incorrect sets among 256
complete ordinary/dot boards, with 4,380 missing word occurrences and no false
positives. Ordinary boards' mean rises from 74.20 to 92.40; dot boards' mean
rises from 377.55 to 383.05. The unequal undercount exaggerated the old relative
dot effect. All 14 historical hyphen boards contain duplicate words, and two
rows are incomplete. The old samples are unpaired and contain only 22 dot
boards; use the new experiment for comparisons. Historical logs are preserved.

The boards previously shown as having 236 and 9 words actually have **308 and
12** respectively. Those were sampled examples, not global extrema:

```text
R E S C       S S X K
H G N E       D S N T
I R A T       W V G T
P B E T       H A Z W
```

The second board's words are `hag, hags, haw, haws, swag, vaw, vaws, wag, wags,
wha, zag, zags`. Full historical audit: [results/history_audit.json](results/history_audit.json).

Run a quick ordinary or original alternate-dice simulation, reproduce the
paired study, or run the historical audit:

```bash
python3 generate_words.py --boards 100 --seed 20261128
python3 generate_words.py --boards 100 --seed 20261128 --dice printed
python3 generate_words.py --boards 100 --seed 20261128 --dice alternate
python3 analyze_variants.py --boards 1000 --seed 20261128
python3 audit_history.py
python3 -m unittest -v
```

The full study takes several minutes. For a smaller subset:

```bash
python3 analyze_variants.py --boards 100 --variants standard,one_two_letter_class,one_three_letter_class,one_plus_operator
```

Results are written to [results/variant_summary.json](results/variant_summary.json)
and [results/variant_boards.csv](results/variant_boards.csv). The JSON records
dictionary, solver, and experiment hashes; the CSV records every base board,
replacement position, removed face, and count. `--output-dir` selects another
destination. Re-running overwrites those generated files. Plotting is optional
and requires Matplotlib:

```bash
python3 plot_results.py
```

The 38 regression tests include an independent oracle that enumerates all
simple paths on tiny boards and fullmatches each resulting pattern with
Python's regex engine. It checks mixed operators as well as literal leaves,
long words, case normalization, `Qu`, diagonals, non-reuse, nullable atoms, and
physical-cell constraints. Three tests cover the printed dice: each special
face replaces `E` or `T` once on a distinct die, every face is a valid solver
tile, and the OpenSCAD face table matches `PRINTED_FACES`.

For a trial board with one guaranteed restricted wildcard:

```python
import random
from generate_words import BoggleSolver, STANDARD_DIES, generate_boggleboard

rng = random.Random(42)
solver = BoggleSolver()  # Build once, reuse across boards.
board = generate_boggleboard(STANDARD_DIES, rng)
row, column = divmod(rng.randrange(16), 4)
board[row][column] = "[ae]"
words = solver.find_words(board)
print(len(words), words)
```

The solver intentionally supports broader rules for experiments than the
recommended game. All patterns match whole words:

| Face/path | Exact semantics |
| --- | --- |
| `A`, `Qu` | Literal letters, case insensitive; `Qu` is one tile and two letters. |
| `.` | Exactly one ASCII letter; choosing `q` does not supply an automatic `u`. |
| `[ae]`, `[rst]`, `[a-c]` | One printed class on one tile; choose exactly one member. Only positive ASCII classes are supported. |
| `A → - → C` | Three adjacent tiles become `[a-c]`, emitting one letter. Endpoints must be single literal letters, in ascending order. Different from one printed `[a-c]` face. |
| `A → ?` | Two tiles become `a?`, emitting zero or one `a`. |
| `A → *` | Two tiles become `a*`, emitting zero or more `a` letters. |
| `A → +` | Two tiles become `a+`, emitting one or more `a` letters. |
| `Qu → +` | Repeats the entire digraph: `(?:qu)+`. This physical-atom convention is explicit, rather than treating the `u` alone as repeatable. |
| `.{1,2}` | One tile emits any one or two letters. Other nonnegative repeat bounds on dot/classes are supported for diagnostics. |
| `.*`, `.+` | One tile emits an arbitrary string (empty allowed only for `.*`); deliberately excluded from bulk experiments. |

Every visited cell, including an operator or a zero-length match, is used at
most once. Leading operators, unfinished/descending ranges, and chained
quantifiers are invalid paths and do not crash. Unsupported face strings raise
`ValueError`. These are defined tile rules, not a general-purpose regex parser.

`solver.find_words(board, min_word_length=3, min_tiles=1,
min_literal_tiles=0, max_special_tiles=None)` applies limits to each candidate
path. Word length counts expanded letters; `min_tiles` counts physical cells.
The default permits `Qu → A` to spell `qua` in two cells. Literal-tile counts
refer to visited alphabetic faces, including range endpoints, with `Qu`
counting once. `max_special_tiles=0` blocks all symbol faces; subtracting that
word set from the full result identifies words that require a special tile
on that same modified board. That differs from words newly added relative to
the original board, since replacement can remove words too.
