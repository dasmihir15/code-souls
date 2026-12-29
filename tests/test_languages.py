"""Check language adapters with real programs and the notes they play."""

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from souls.catalog import BUILTINS, build_examples, example
from souls.compose import compile_score
from souls.instruments import STYLES
from souls.languages import MissingGrammar
from souls.live import Live, stamp
from souls.render import BUILD, ROOT, midi
from souls.server import validate
from souls.source import analyze, sources, supported
from souls.styles import arrange
from souls.tonality import transpose

STUDY = ROOT / "examples/ten_languages"
NAMES = ["Python", "JavaScript", "TypeScript", "Rust", "Go", "Java", "C", "C++", "C#", "Swift"]
EXTS = ["py", "js", "ts", "rs", "go", "java", "c", "cpp", "cs", "swift"]
INPUTS = dict(zip(EXTS, NAMES, strict=True))
EXPRESSIONS = {
    "go": "package seq\nfunc f(x, y int) int { return EXPR }",
    "java": "class Calc { static int f(int x, int y) { return EXPR; } }",
    "c": "int f(int x, int y) { return EXPR; }",
    "cpp": "int Calc::f(const int& x, const int& y) { return EXPR; }",
    "cs": "class Calc { public int F(int x, int y) => EXPR; }",
    "swift": "func calc(from x: Int, to y: Int) -> Int { return EXPR }",
}
PRODUCTS = {
    "go": "package seq\nfunc prod(xs []int) int { n:=1; for _, x := range xs { n *= x }; return n }",
    "java": "class Math { int prod(int[] xs) { int n=1; for(int x:xs) n*=x; return n; } }",
    "c": "int prod(int k){ int n=1; while (k>0) {n*=k; k--;} return n; }",
    "cpp": "int prod(const std::vector<int>& xs){int n=1;for(auto x:xs)n*=x;return n;}",
    "cs": "int Product(int[] xs){int n=1;foreach(var x in xs) n*=x;return n;}",
    "swift": "func prod(_ xs: [Int]) -> Int {var n = 1\nfor x in xs {n *= x}\nreturn n}",
}
LOOPS = {
    "go": "package seq\nfunc run(n int) int { a,b:=0,1; for i:=0;i<n;i++ {a,b=b,a+b};return a}",
    "java": "class X{int run(int n){int a=0,b=1;while(n-->0){int t=a+b;a=b;b=t;}return a;}}",
    "c": "int run(int n){int a=0,b=1;while(n-->0){int t=a+b;a=b;b=t;}return a;}",
    "cpp": "int run(int n){int a=0,b=1;while(n-->0){int t=a+b;a=b;b=t;}return a;}",
    "cs": "int Run(int n){int a=0,b=1;while(n-->0){int t=a+b;a=b;b=t;}return a;}",
    "swift": "func run(_ n:Int) -> Int {var a = 0, b = 1\nfor _ in 0..<n { (a,b) = (b,a+b) }\nreturn a}",
}


def compile_one(ext, code):
    return compile_score({"snippet." + ext: code})


class LanguageInputs(unittest.TestCase):
    def test_no_optional_grammars_required_for_python_examples(self):
        with (
            patch("souls.catalog.TRACK_IDS", ["ten_languages", "fibonacci"]),
            patch("souls.catalog.complete", return_value=False),
            patch("souls.languages.grammar", side_effect=MissingGrammar("Parser missing")),
            patch("souls.catalog.export") as write,
        ):
            build_examples()
            self.assertEqual([call.args[0].title for call in write.call_args_list], ["Fibonacci"])

    def test_files_folders_and_live_accept_the_same_source(self):
        files = sources(STUDY)
        self.assertEqual([Path(name).suffix[1:] for name in files], EXTS)
        self.assertEqual(set(files), {p.name for p, *_ in stamp(STUDY)})
        for ext in ("go", "java", "c", "h", "cpp", "cc", "cxx", "hpp", "hh", "hxx", "cs", "swift"):
            self.assertTrue(supported("src/input." + ext), ext)
        self.assertFalse(supported("vendor/a.go"))
        self.assertFalse(supported("obj/Debug/a.cs"))
        self.assertFalse(supported("DerivedData/generated.swift"))
        self.assertIn("ten_languages", BUILTINS)
        self.assertEqual(files, example("ten_languages"))

    def test_literal_is_python_only(self):
        for ext in EXTS[1:]:
            with self.assertRaisesRegex(ValueError, "one Python"):
                compile_score({"main." + ext: "test"}, mode="literal")


class TenLanguages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for suffix in (
            "javascript",
            "typescript",
            "rust",
            "go",
            "java",
            "c",
            "cpp",
            "c_sharp",
            "swift",
        ):
            package = "tree_sitter_" + suffix
            if not (BUILD / "grammars" / package).is_dir() and not importlib.util.find_spec(
                package
            ):
                raise unittest.SkipTest("Install the optional parsers in requirements.txt")

    def test_the_local_study_builds_offline_without_downloading_packages(self):
        with (
            patch("souls.catalog.TRACK_IDS", ["ten_languages", "requests"]),
            patch("souls.catalog.complete", return_value=False),
            patch(
                "souls.catalog.package", side_effect=AssertionError("Unexpected package download")
            ),
            patch("souls.catalog.export") as write,
        ):
            build_examples()
            write.assert_called_once()
            self.assertEqual(write.call_args.args[0].title, "Ten Languages")

    def test_module_cues_end_on_the_last_source_line(self):
        examples = {
            "values.swift": "let answer = 42",
            "values.cpp": "constexpr int answer = 42;",
            "values.ts": "const answer = 42;",
            "values.go": "package values",
        }
        for name, source in examples.items():
            for ending in ("", "\n", "\r\n"):
                with self.subTest(name=name, ending=ending):
                    score = compile_score({name: source + ending})
                    self.assertEqual(score.cues[0]["kind"], "module")
                    self.assertEqual((score.cues[0]["line"], score.cues[0]["end"]), (1, 1))
        header = compile_score({"unit.cpp": '#include "values.h"\n'})
        self.assertEqual(header.cues[0]["end"], 1)
        score = compile_score({"values.swift": "let a = 1\nlet b = a + 1\n"})
        self.assertEqual(score.cues[0]["end"], 2)

    def test_same_algorithm_different_identifiers_and_syntax(self):
        for file in sorted(STUDY.glob("*.*")):
            with self.subTest(path=file.name):
                files = {file.name: file.read_text()}
                s = validate(dict(files=files, mode="symphonic", title="One function"))
                self.assertEqual(s.metadata()["languages"], [INPUTS[file.suffix[1:]]])
                self.assertEqual((s.project.functions, s.project.warnings), (1, []))
                (v,) = s.project.voices
                self.assertEqual(v.answers, [1, 2])
                self.assertEqual(v.branches, 1)
                self.assertEqual((s.bpm, s.shift), (80, 0))
                self.assertEqual(s.cues[0]["theme"], [0, 3, 1, 4, 3, 0, 2, 2, 3])
                self.assertEqual(s.cues[1]["detail"], "Recursive echoes · celesta")
                rename = re.sub(r"\b" + re.escape(v.name) + r"\b", "renamed", file.read_text())
                self.assertEqual(compile_score({file.name: rename}).notes, s.notes)

    def test_expressions_change_by_operation_and_argument_order(self):
        for expr in ("x-y", "y-x", "x+y", "x*y", "x/y", "x%y", "x+100"):
            target = compile_one("py", "def f(x,y): return " + expr)
            for ext, template in EXPRESSIONS.items():
                with self.subTest(language=ext, expr=expr):
                    # Spaces are significant for custom operators in Swift.
                    source = template.replace("EXPR", " ".join([expr[0], expr[1], expr[2:]]))
                    s = compile_one(ext, source)
                    self.assertEqual(s.project.functions, 1)
                    self.assertEqual(s.cues[0]["theme"], target.cues[0]["theme"])

    def test_iteration_and_accumulation_use_actual_bindings(self):
        product = compile_one("py", "def f(xs):\n n=1\n for x in xs: n*=x\n return n")
        coupled = compile_score(example("fibonacci"))
        for ext in EXPRESSIONS:
            with self.subTest(language=ext):
                p = compile_one(ext, PRODUCTS[ext])
                self.assertEqual(p.project.voices[0].loops, 1)
                self.assertEqual(p.cues[0]["theme"], product.cues[0]["theme"])
                loop = compile_one(ext, LOOPS[ext])
                self.assertEqual(loop.project.voices[0].loops, 1)
                self.assertEqual(loop.cues[0]["theme"], coupled.cues[0]["theme"])

    def test_receivers_and_scopes(self):
        for ext, src, name in (
            ("go", "package x\nfunc (t *Tree) Step(n int) int {return t.Step(n-3)}", "Step"),
            ("java", "class X {int step(int n){ return this.step(n-3); }}", "step"),
            ("c", "static int* run(int n){return run(n-3);}", "run"),
            ("cpp", "struct X { int step(int n){return this->step(n-3);} };", "step"),
            ("cs", "class X {int Step(int n) => this.Step(n-3);}", "Step"),
            ("swift", "struct X {func step(n: Int) -> Int {return self.step(n: n - 3)}}", "step"),
        ):
            with self.subTest(language=ext):
                (v,) = compile_one(ext, src).project.voices
                self.assertEqual(v.name, name)
                self.assertEqual(v.answers, [3])

    def test_headers_and_syntax_errors(self):
        for ext in ("hpp", "hh", "hxx", "cc", "cxx", "cpp", "h"):
            s = compile_one(ext, "namespace test { inline int f(int a){return a+1;} }")
            self.assertEqual(s.metadata()["languages"], ["C++"])
            self.assertEqual(s.cues[0]["name"], "f")
        self.assertEqual(compile_one("h", "int sum(int a, int b);").metadata()["languages"], ["C"])
        for ext in EXPRESSIONS:
            with self.subTest(language=ext):
                broken = {"bad." + ext: "(((( { [ "}
                with self.assertRaisesRegex(ValueError, "line"):
                    analyze(broken)
                parsed = analyze(dict(broken, **{"ok.py": "return_value = 1"}))
                self.assertEqual(len(parsed.warnings), 1)
                self.assertEqual(parsed.files, 1)

    def test_changing_the_lag_moves_only_the_eighth_position(self):
        files = example("ten_languages")
        for path, text in files.items():
            with self.subTest(path=path):
                # Give the sequence three base cases, then add the last and third-last terms.
                source = text.replace(" < 2", " < 3").replace(" >= 2", " >= 3")
                source = source.replace("0 | 1 =>", "0 | 1 | 2 =>")
                shifted = re.sub(r"-\s*2\)", "- 3)", source)
                score = compile_score({path: shifted})
                self.assertEqual(score.project.voices[0].answers, [1, 3])
                self.assertEqual(score.cues[0]["theme"], [0, 3, 1, 4, 3, 0, 2, 3, 3])
                altered = compile_score({path: text.replace(" + ", " + 2 * ")})
                self.assertNotEqual(
                    altered.cues[0]["theme"], compile_score({path: text}).cues[0]["theme"]
                )

    def test_preprocessor_recovery_keeps_only_complete_functions(self):
        c = '#include "api.h"\nvoid (LIB_DECL *release)(void* p);\nint plus(int x){return x+1;}'
        cpp = (
            "#include <utility>\nint minus(int x){return x-1;}\n"
            "class Foo {public: operator bool() const {return true;}};\nLIB_END"
        )
        for ext, source, expected in (
            ("c", c, ["plus"]),
            ("hpp", cpp, ["minus", "operator bool() const"]),
        ):
            with self.subTest(ext=ext):
                score = compile_one(ext, source)
                self.assertEqual([v.name for v in score.project.voices], expected)
                self.assertEqual(len(score.project.warnings), 1)
                self.assertIn("Partial", score.project.warnings[0])
                self.assertIn("snippet." + ext, score.project.warnings[0])
        with self.assertRaisesRegex(ValueError, "line"):
            compile_one("c", '#include "file.h"\nint bad(((')

    def test_partial_headers_and_macro_test_blocks_play_complete_fragments_once(self):
        header = '#include "api.h"\nvoid (LIB_DECL *release)(void* p);\nint ok(int x);'
        block = '#include "tests.h"\nTEST_CASE("two") { int x = 1; while(x<4){x *= 2;} }'
        files = {"api.h": header, "tests/check.cpp": block}
        project = analyze(files)
        self.assertEqual((project.files, project.functions), (2, 0))
        self.assertEqual([v.kind for v in project.voices], ["module", "module"])
        self.assertEqual([v.loops for v in project.voices], [0, 1])
        self.assertEqual(project.voices[1].logic.operations["*"], 1)
        self.assertEqual(len(project.warnings), 2)
        self.assertTrue(all("Partial" in w and "fragment" in w for w in project.warnings))
        self.assertEqual(
            compile_score(files).notes, compile_score(dict(reversed(files.items()))).notes
        )
        for broken in ('#include "x.h"\nint broken(((', "int bad((("):
            with self.assertRaisesRegex(ValueError, "line"):
                compile_one("c", broken)

    def test_live_keeps_updating_alongside_a_known_partial_file(self):
        def fake_export(score, path):
            for suffix in (".mp3", ".json", ".mid"):
                path.with_suffix(suffix).write_bytes(b"")
            return score.metadata()

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("souls.live.export", side_effect=fake_export),
        ):
            root = Path(tmp)
            header = root / "util.h"
            header.write_text(
                '#include "api.h"\nvoid (LIB_DECL *release)(void* p);\nint f(){return 1;}'
            )
            file = root / "calc.go"
            file.write_text("package test\nfunc calc(x int) int { return x + 1 }")
            live = Live(root, delay=0)
            live.step()
            old = live.current["id"]
            file.write_text("package test\nfunc calc(x int) int { return x * 2 }")
            live.step()
            self.assertNotEqual(live.current["id"], old)
            current = live.current["id"]
            file.write_text("package test\nfunc calc(")
            live.step()
            self.assertEqual(live.current["id"], current)
            self.assertEqual(live.state, "Waiting for valid source")

    def test_ten_equal_passages_in_score_midi_and_each_band(self):
        files = sources(STUDY)
        s = compile_score(files)
        self.assertFalse(s.project.warnings)
        self.assertEqual((s.project.functions, s.bpm, s.duration), (10, 80, 129))
        entries = s.cues[:-1:2]
        self.assertEqual([c["language"] for c in entries], NAMES)
        self.assertEqual([c["time"] for c in entries], list(range(0, 120, 12)))
        self.assertEqual(len({c["lead"] for c in entries}), 10)
        self.assertEqual(midi(s), midi(compile_score(dict(reversed(files.items())))))
        meta = json.loads(json.dumps(dict(s.metadata(), notes=s.notes)))
        self.assertEqual(set(meta["languages"]), set(NAMES))
        target = [62, 69, 65, 72, 69, 62, 67, 67, 69]
        reference = None
        for i in range(10):
            onsets = [
                round(t - 16 * i, 5)
                for t, _, _, _, _, pan in s.notes
                if 16 * i - 0.03 <= t < 16 * i + 7.9 and pan in (0.1, 0.12)
            ]
            reference = reference or onsets
            self.assertEqual(onsets, reference)
            notes = [
                p
                for t, _, p, _, _, pan in s.notes
                if 16 * i - 0.03 <= t < 16 * i + 7.9 and pan in (0.1, 0.12)
            ]
            self.assertEqual(notes, target)
        for style, parts in STYLES.items():
            mix = arrange(transpose(meta, 2, "minor"), style)
            for i in range(10):
                notes = [
                    p
                    for t, v, p, _, _, pan in mix.notes
                    if 16 * i - 0.03 <= t < 16 * i + 7.9
                    and pan == 0.1
                    and v == next(iter(parts.values()))
                ]
                self.assertEqual(notes, target, (style, i))
