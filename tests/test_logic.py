"""Musical invariants measured from the actual score, independent of cue text."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from souls.catalog import BUILTINS, example
from souls.compare import differences, score_pair
from souls.compose import compile_score
from souls.instruments import STYLES
from souls.live import Live, accents
from souls.render import encode, midi
from souls.source import sources
from souls.styles import arrange
from souls.tonality import transpose

SORTS = Path(__file__).resolve().parents[1] / "examples/sorting"


def compile_one(code, filename="input.py", **options):
    return compile_score({filename: code}, **options)


def opening(score, beat=0):
    # Lead notes only, normalized to the source's home key.
    return tuple(
        pitch - score.shift
        for t, _, pitch, _, _, pan in score.notes
        if beat - 0.03 <= t < beat + 7.9 and pan in (0.12, 0.1)
    )


def distance(a, b):
    return sum(abs(x - y) for x, y in zip(opening(a), opening(b), strict=True))


class LogicTests(unittest.TestCase):
    def test_every_band_retains_the_rewrite_and_the_contrast_in_all_keys(self):
        original = compile_score(example("sorting"))
        meta = dict(original.metadata(), notes=original.notes)
        for style, parts in STYLES.items():
            lead = next(iter(parts.values()))
            for root in range(12):
                for mode in ("major", "minor"):
                    with self.subTest(style=style, root=root, mode=mode):
                        track = arrange(transpose(meta, root, mode), style)
                        a, b, c = [
                            [
                                p
                                for t, voice, p, _, _, pan in track.notes
                                if start - 0.05 <= t < start + 7.9 and voice == lead and pan == 0.1
                            ]
                            for start in (0, 32, 64)
                        ]
                        self.assertEqual([len(a), len(b), len(c)], [9, 9, 9])
                        changes = [i for i, (x, y) in enumerate(zip(a, b), 1) if x != y]
                        self.assertEqual(changes, [7])
                        self.assertGreaterEqual(sum(x != y for x, y in zip(a, c)), 6)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("c++"), "Renderer required")
    def test_renaming_changes_midi_labels_but_preserves_the_mp3(self):
        code = next(iter(example("merge_sort").values()))
        rename = code.replace("merge_sort", "_fn").replace("merge", "join").replace("left", "lower")
        a, b = compile_one(code), compile_one(rename)
        self.assertNotEqual(midi(a), midi(b))
        with tempfile.TemporaryDirectory() as tmp:
            before, after = Path(tmp) / "a.mp3", Path(tmp) / "b.mp3"
            encode(a, before)
            encode(b, after)
            self.assertEqual(before.read_bytes(), after.read_bytes())

    def test_sorting_album_tracks_the_played_theme_in_beats(self):
        self.assertIn("sorting", BUILTINS)
        score = compile_score(example("sorting"), bpm=120)
        self.assertEqual([cue["time"] for cue in score.cues[::4]], [0, 16, 32, 48])
        for i, cue in enumerate(score.cues):
            self.assertEqual(len(cue["theme"]), 9)
            self.assertIn("reason", cue)
            self.assertEqual(len(cue["beats"]), 9)
            offsets = [
                t - 8 * i
                for t, _, _, _, _, pan in score.notes
                if 8 * i - 0.02 <= t < 8 * i + 7.9 and pan == 0.12
            ]
            for beat, played in zip(
                (t for t in cue["beats"] if t is not None), offsets, strict=True
            ):
                self.assertAlmostEqual(beat, played, delta=0.012)
        a, b, c, closing = score.cues[::4]
        self.assertEqual(a["theme"], closing["theme"])
        self.assertEqual(a["name"], c["name"])
        self.assertEqual(sum(i == j for i, j in zip(a["theme"], b["theme"])), 8)
        self.assertNotEqual(a["theme"][:4], c["theme"][:4])

    def test_alpha_renaming_preserves_the_whole_performance(self):
        original = next(iter(example("merge_sort").values()))
        rewritten = original
        for old, new in [
            ("merge_sort", "_f"),
            ("merge", "_combine"),
            ("values", "xs"),
            ("left", "aa"),
            ("right", "bb"),
            ("result", "buffer"),
            ("split", "mid"),
        ]:
            rewritten = rewritten.replace(old, new)
        a = compile_one(original, title="First")
        b = compile_one(rewritten, "elsewhere.py", title="Second")
        self.assertNotEqual(a.project.fingerprint, b.project.fingerprint)
        self.assertEqual(b.cues[0]["name"], "_f")
        self.assertEqual((a.bpm, a.shift), (b.bpm, b.shift))
        self.assertEqual(differences(a, b), (len(a.notes), []))
        accents(a)
        accents(b)
        self.assertEqual(a.notes, b.notes)

    def test_roles_survive_renaming_but_direction_and_operations_sound_different(self):
        def phrase(expr):
            return opening(compile_one(f"def f(x, y): return {expr}"))

        phrases = {phrase(e) for e in ("x+y", "x-y", "y-x", "x*y", "x/y", "x%y", "x+x")}
        self.assertEqual(len(phrases), 7)
        self.assertEqual(phrase("y-x"), opening(compile_one("def cost(a,b): return b-a")))
        self.assertNotEqual(phrase("x < y"), phrase("x > y"))
        self.assertNotEqual(phrase("x"), phrase("y"))
        self.assertNotEqual(phrase("x + 1"), phrase("x + 100"))
        self.assertNotEqual(phrase("(x+y)*2"), phrase("x+y*2"))

    def test_operator_relatives_and_local_roles(self):
        def subject(body):
            return opening(compile_one("def run(x,y): " + body))

        for a, b in [
            ("return x and y", "return x or y"),
            ("return x < y", "return x <= y"),
            ("return x & y", "return x | y"),
            ("return x/2", "return x//2"),
            ("return x+1", "return x+2"),
            ("a=x; b=y; return a-b", "a=x; b=y; return b-a"),
            ("a=x*2; b=y*2; return a/b", "a=x*2; b=y*2; return b/a"),
        ]:
            with self.subTest(a=a, b=b):
                self.assertNotEqual(subject(a), subject(b))
        self.assertEqual(subject("a=x; b=y; return b-a"), subject("return y-x"))

    def test_adding_loop_variables_alone_does_not_imply_a_recurrence(self):
        reference = opening(compile_score(example("fibonacci")))
        temporary = """def seq(n):
    x, y = 0, 1
    while n:
        t = x + y
        x = y
        y = t
        n -= 1
    return x"""
        unrelated = """def count(xs):
    left, right = 0, 0
    for x in xs:
        left += x
        right += 1
    return left + right"""
        product = """def f(n):
    if n < 2: return 1
    return f(n - 1) * f(n - 2) + 1"""
        self.assertEqual(reference, opening(compile_one(temporary)))
        self.assertNotEqual(reference, opening(compile_one(unrelated)))
        self.assertNotEqual(reference, opening(compile_one(product)))

    def test_top_down_and_bottom_up_divisions_share_the_turn(self):
        reference = compile_score(example("merge_sort"))
        bottom_up = """def sort(xs):
    size = 1
    while size < len(xs):
        for i in range(0, len(xs), 2*size):
            a = xs[i:i+size]
            b = xs[i+size:i+2*size]
            xs[i:i+2*size] = combine(a,b)
        size *= 2
    return xs"""
        loop = compile_one(bottom_up)
        self.assertEqual(opening(reference)[:4], opening(loop)[:4])
        self.assertNotEqual(loop.notes, reference.notes)
        # The two voices fan out in the first bar, then meet on the next root.
        for s in (reference, loop):
            a, b = [
                [p for t, _, p, _, _, pos in s.notes if 8 <= t < 16 and pos == pan]
                for pan in (-0.53, 0.53)
            ]
            self.assertEqual(len(a), 6)
            self.assertEqual(len(b), 6)
            self.assertEqual((a[0], a[-1]), (b[0], b[-1]))
            self.assertTrue(a[0] > a[1] > a[2] and b[0] < b[1] < b[2])
            self.assertTrue(a[3] < a[4] < a[5] and b[3] > b[4] > b[5])

    def test_a_comparison_changes_an_inner_note_without_losing_the_split(self):
        for name in ("merge_sort", "sorting"):
            code = next(iter(example(name).values()))
            ascending = compile_one(code)
            descending = compile_one(code.replace("<=", ">="))
            self.assertEqual(opening(ascending)[:4], opening(descending)[:4])
            self.assertGreater(distance(ascending, descending), 0)
            self.assertLess(distance(ascending, descending), 6)

    def test_the_returned_accumulator_and_recursive_reduction_share_a_subject(self):
        def reductions(operator, start):
            loop = f"""def collect(n):
    value = {start}
    for i in range(1, n + 1):
        value {operator}= i
    return value"""
            direct = f"""def solve(k):
    if k <= 0: return {start}
    return k {operator} solve(k - 1)"""
            scores = [
                compile_one(code)
                for code in (
                    loop,
                    loop.replace(f"value {operator}=", f"value = value {operator}"),
                    direct,
                )
            ]
            a, b, c = scores
            self.assertEqual(len({(s.bpm, s.shift) for s in scores}), 1)
            self.assertEqual(opening(a), opening(b))
            self.assertEqual(opening(a)[:5], opening(c)[:5])
            self.assertNotEqual(a.notes, c.notes)
            return a, c

        product, factorial = reductions("*", 1)
        total, triangle = reductions("+", 0)
        self.assertGreater(distance(factorial, triangle), 2 * distance(product, factorial))
        self.assertGreater(distance(total, product), 2 * distance(total, triangle))
        # A loop counter is not the result of every function.
        unrelated = compile_one("def f(xs):\n n=0\n for x in xs: n+=1\n return xs")
        self.assertNotEqual(opening(unrelated), opening(total))

    def test_returned_reductions_across_languages(self):
        reference = compile_one("def f(n): return 1 if n <= 1 else n * f(n-1)")
        try:
            for path, code in (
                ("a.js", "function p(x) {let s=1; for(let i=1;i<=x;i++) s*=i; return s}"),
                ("b.ts", "const g = (n:number): number => n<2 ? 1 : n*g(n-1);"),
                ("c.rs", "fn grow(n: u32)->u32 {let mut s = 1; for k in 1..=n { s *= k; } s}"),
            ):
                self.assertEqual(opening(reference)[:5], opening(compile_one(code, path))[:5], path)
        except RuntimeError as error:
            self.skipTest(str(error))

    def test_foreign_receivers_and_shadowed_arguments_are_not_local_calls(self):
        for expr in ["x.helper()", "helper(x)"]:
            score = compile_one(f"def caller(x,helper): return {expr}\ndef helper(x): return x")
            self.assertFalse(any(n[-1] == 0.51 for n in score.notes))

    def test_caller_quotes_the_callee_even_after_a_private_rename(self):
        def program(op, name="helper"):
            return {
                "a.py": f"def use(x, y): return {name}(x, y)\ndef {name}(a, b): return a {op} b"
            }

        before, renamed = score_pair(program("+"), program("+", "_adjust"), "Pair")
        self.assertEqual(before.notes, renamed.notes)
        a, b = score_pair(program("+"), program("-"), "Pair")

        def replies(s):
            return [n[2] for n in s.notes if n[0] < 32 and n[-1] == 0.51]

        self.assertTrue(replies(a))
        self.assertNotEqual(replies(a), replies(b))

    def test_merge_rewrites_share_more_music_than_same_named_quicksort(self):
        original, rewrite, pivot = [compile_one(code) for code in sources(SORTS).values()]
        split = compile_score(example("merge_sort"))
        for alternative in (rewrite, split):
            self.assertEqual((original.shift, original.bpm), (alternative.shift, alternative.bpm))
            self.assertEqual(len(opening(alternative)), 9)
            self.assertEqual(opening(original)[:4], opening(alternative)[:4])
            self.assertLess(distance(original, alternative) * 2, distance(original, pivot))
        self.assertGreaterEqual(distance(original, pivot), 16)
        self.assertNotEqual(original.notes, rewrite.notes)
        # Swapping the definition order of a helper and its caller keeps the entry theme.
        root, helper = next(iter(example("merge_sort").values())).split("\n\n\n")
        self.assertEqual(split.notes, compile_one(helper + "\n\n" + root).notes)

    def test_renamed_recurrence_keeps_the_familiar_melody(self):
        loop, recursive = example("fibonacci").values()
        a = compile_one(loop.replace("fibonacci", "run"))
        b = compile_one(recursive.replace("fibonacci", "solve"))
        c = compile_one(recursive.replace(" + ", " * "))
        self.assertEqual(opening(a), (62, 69, 65, 72, 69, 62, 67, 67, 69))
        self.assertEqual(opening(a), opening(b))
        self.assertEqual((a.shift, a.bpm), (b.shift, b.bpm))
        self.assertNotEqual(opening(b), opening(c))
        self.assertNotEqual(a.notes, b.notes)

    def test_project_name_and_access_convention_do_not_select_the_music(self):
        f = "def f(a,b): return a*b\ndef g(a,b): return a-b\n"
        src = f + "def h(x): return f(x,x)\ndef k(x): return g(x,2)\n" + f * 9
        a = compile_one(src, title="First")
        b = compile_one(src.replace("g(", "_next("), title="Second")
        self.assertEqual((a.shift, a.bpm), (b.shift, b.bpm))
        self.assertEqual(a.notes, b.notes)

    def test_tree_sitter_uses_operand_roles_and_agrees_across_languages(self):
        target = opening(compile_one("def f(x,y): return y-x"))
        try:
            for ext, template in (
                ("js", "function distance(p,q) {return EXPR;}"),
                ("ts", "const difference = (p: number, q: number) => EXPR;"),
                ("rs", "fn example(p: i32, q: i32) -> i32 { EXPR }"),
            ):

                def phrase(expr, template=template, ext=ext):
                    return opening(compile_one(template.replace("EXPR", expr), "x." + ext))

                self.assertEqual(target, phrase("q-p"), ext)
                self.assertNotEqual(target, phrase("p-q"), ext)
            scores = [
                compile_one(text.replace("fibonacci", "run"), name)
                for name, text in example("polyglot").items()
            ]
            self.assertEqual(len({opening(s) for s in scores}), 1)
        except RuntimeError as error:
            self.skipTest(str(error))

    def test_loop_data_flow_and_recursion_cross_languages(self):
        reference = opening(compile_score(example("fibonacci")))
        try:
            for path, code in (
                (
                    "one.js",
                    """function grow(n) {
                    let a=0, b=1;
                    for(let i=0;i<n;i++) [a,b] = [b,a+b];
                    return a
                }""",
                ),
                (
                    "two.ts",
                    """function grow(n:number) {
                    let a=0, b=1;
                    while(n--) {const next=a+b; a=b; b=next}
                    return a
                }""",
                ),
                (
                    "three.rs",
                    """fn grow(n:u64)->u64 {
                    let (mut a, mut b)=(0,1);
                    for _ in 0..n { (a,b)=(b,a+b); }
                    a
                }""",
                ),
            ):
                self.assertEqual(reference, opening(compile_one(code, path)))
            self.assertNotEqual(
                reference,
                opening(
                    compile_one("function grow(n) {return n<2 ? 1 : grow(n-1)*grow(n-2)+1}", "x.js")
                ),
            )
            self.assertEqual(
                opening(compile_one("def f(a,b):return b-a")),
                opening(compile_one("function g(a,b){ const x=a, y=b; return y-x; }", "x.js")),
            )
        except RuntimeError as error:
            self.skipTest(str(error))

    def test_silent_live_rename_refreshes_labels_without_rendering_or_swapping(self):
        with tempfile.TemporaryDirectory() as tmp, patch("souls.live.export") as encode:

            def fake(score, path):
                meta = dict(score.metadata(), notes=score.notes, bytes=3, wave=[90])
                path.write_bytes(b"mp3")
                path.with_suffix(".mid").write_bytes(midi(score))
                path.with_suffix(".json").write_text(json.dumps(meta))
                return meta

            encode.side_effect = fake
            live = Live(tmp, delay=0)
            path = Path(tmp) / "a.py"
            path.write_text("def f(x,y): return x-y")
            live.step()
            first = live.current["generation"]
            path.write_text("def distance(a,b): return a-b")
            live.step()
            self.assertEqual(first, live.current["generation"])
            self.assertEqual(encode.call_count, 1)
            meta, files = live.takes[first]
            self.assertEqual(json.loads(files["json"])["cues"][0]["name"], "distance")
            self.assertIn(b"distance", files["mid"])
            self.assertEqual(files["mp3"], b"mp3")
            self.assertEqual(meta["wave"], [90])
            path.write_text("def distance(a,b): return b-a")
            live.step()
            self.assertNotEqual(first, live.current["generation"])
            self.assertEqual(encode.call_count, 2)

    def test_literal_remains_spelling_sensitive(self):
        a = compile_one("def f(x): return x", mode="literal")
        b = compile_one("def distance(n): return n", mode="literal")
        self.assertNotEqual(a.notes, b.notes)
