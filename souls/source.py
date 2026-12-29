"""Read source as data. No source imports, execution or dependency resolution."""

import ast
import hashlib
import io
import os
import tokenize
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from .logic import Bindings, Logic, link_calls
from .themes import setting, theme

SKIP = {"venv", "env", "__pycache__", "build", "dist", "node_modules", "site-packages", "vendor"}
MAX_BYTES = 12 * 1024 * 1024
MAX_FILES = 3000
ALBUM_BYTES = 64 * 1024 * 1024
ALBUM_FILES = 16000


def limits(album=False):
    return (ALBUM_FILES, ALBUM_BYTES) if album else (MAX_FILES, MAX_BYTES)


LANGUAGES = {
    ".py": "Python",
    ".js": "JavaScript",
    ".cjs": "JavaScript",
    ".mjs": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".hh": "C++",
    ".hxx": "C++",
    ".C": "C++",
    ".H": "C++",
    ".cs": "C#",
    ".swift": "Swift",
}
EXTENSIONS = tuple(LANGUAGES)
LANGUAGE_HINT = "Choose a source file in " + ", ".join(dict.fromkeys(LANGUAGES.values())) + "."
SKIP.update(("target", "obj", "DerivedData", "Pods"))


def supported(path):
    return (
        str(path).endswith(EXTENSIONS)
        and not str(path).endswith((".min.js", ".d.ts"))
        and not any(p.startswith(".") or p in SKIP for p in Path(path).parts)
    )


def sources(path, *, album=False):
    max_files, max_bytes = limits(album)
    root = Path(path)
    if root.is_file():
        root = root.resolve()
        paths = [root]
        root = root.parent
    else:
        paths = []
        for current, dirs, files in os.walk(root):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP)
            paths.extend(Path(current) / f for f in files if supported(f))
            if len(paths) > max_files:
                raise ValueError(f"Select at most {max_files} supported files.")
    result = {}
    size = 0
    for p in sorted(paths):
        if p.is_symlink() or not p.is_file() or p.suffix not in EXTENSIONS:
            continue
        size += p.stat().st_size
        if size > max_bytes:
            raise ValueError(f"Select at most {max_bytes // 1024**2} MiB of source.")
        if p.suffix == ".py":
            with tokenize.open(str(p)) as f:
                content = f.read()
        else:
            content = p.read_text(encoding="utf-8-sig")
        result[p.relative_to(root).as_posix()] = content
    return result


@dataclass
class Voice:
    path: str
    name: str
    line: int
    end: int
    kind: str
    shape: bytes
    calls: list = field(default_factory=list)
    answers: list = field(default_factory=list)
    loop: list = field(default_factory=list)
    branches: int = 0
    depth: int = 0
    loops: int = 0
    logic: Logic = field(default_factory=Logic)
    incoming: int = 0
    reply: "Voice | None" = field(default=None, repr=False, compare=False)
    language: str = ""
    asynchronous: bool = False

    def __post_init__(self):
        if not self.language:
            self.language = LANGUAGES[Path(self.path).suffix]

    @cached_property
    def theme(self):
        return theme(self)

    def reference(self):
        return {
            "file": self.path,
            "name": self.name,
            "line": self.line,
            "end": self.end,
            "kind": self.kind,
        }


@dataclass
class Project:
    voices: list
    lines: int
    files: int
    functions: int
    fingerprint: str
    warnings: list
    tokens: list = field(default_factory=list)
    line_counts: dict = field(default_factory=dict)

    @property
    def language_study(self):
        """Play short translations in order, with equal time for each subject."""
        return (
            4 <= self.functions <= 10
            and self.lines <= 350
            and self.files == self.functions == len(self.voices)
            and len({v.language for v in self.voices}) == self.files
        )

    @property
    def home(self):
        return setting(self.voices[:1] if self.language_study else self.voices)


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
LOOPS = (ast.For, ast.AsyncFor, ast.While, ast.comprehension)
BRANCHES = (ast.If, ast.IfExp, ast.Match, ast.Try, ast.ExceptHandler)
OPERATORS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.MatMult: "@",
    ast.Div: "/",
    ast.FloorDiv: "//",
    ast.Mod: "%",
    ast.Pow: "**",
    ast.BitAnd: "&",
    ast.BitOr: "|",
    ast.BitXor: "^",
    ast.LShift: "<<",
    ast.RShift: ">>",
    ast.And: "&&",
    ast.Or: "||",
    ast.Not: "!",
    ast.Invert: "~",
    ast.USub: "neg",
    ast.Lt: "<",
    ast.Gt: ">",
    ast.LtE: "<=",
    ast.GtE: ">=",
    ast.Eq: "==",
    ast.NotEq: "!=",
    ast.In: "in",
    ast.NotIn: "not in",
    ast.Is: "is",
    ast.IsNot: "is not",
}


def walk_scope(body):
    stack = [(n, 0, None) for n in reversed(body)]
    while stack:
        node, depth, loop = stack.pop()
        if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
            continue
        yield node, depth, loop
        nested = depth + int(isinstance(node, LOOPS + BRANCHES))
        if isinstance(node, LOOPS):
            loop = node
        stack.extend((child, nested, loop) for child in reversed(list(ast.iter_child_nodes(node))))


def parameters(owner):
    if not isinstance(owner, FUNCTIONS):
        return []
    args = owner.args
    return [
        arg.arg
        for arg in (*args.posonlyargs, *args.args, args.vararg, *args.kwonlyargs, args.kwarg)
        if arg
    ]


def direct_target(node, bindings):
    if isinstance(node.func, ast.Name) and bindings.slot(node.func.id) is None:
        return node.func.id
    if isinstance(node.func, ast.Attribute) and getattr(node.func.value, "id", "") in (
        "self",
        "cls",
    ):
        return node.func.attr


def recursive(value, bindings, name):
    if isinstance(value, ast.Name):
        return value.id in bindings.recursive_results
    return isinstance(value, ast.Call) and direct_target(value, bindings) == name


def expression(node, bindings, loop, name):
    logic = bindings.logic
    if isinstance(node, ast.Name):
        if isinstance(node.ctx, ast.Load):
            bindings.read(node.id)
    elif isinstance(node, ast.Return) and isinstance(node.value, ast.Name):
        bindings.results.add(node.value.id)
    elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        for dst in targets:
            value = node.value
            if isinstance(dst, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)):
                pairs = zip(dst.elts, value.elts)
            else:
                pairs = [(dst, value)]
            for target, src in pairs:
                if not isinstance(target, ast.Name):
                    continue
                addition = None
                if (
                    isinstance(src, ast.BinOp)
                    and isinstance(src.op, ast.Add)
                    and isinstance(src.left, ast.Name)
                    and isinstance(src.right, ast.Name)
                ):
                    addition = (src.left.id, src.right.id)
                if (
                    loop
                    and isinstance(src, ast.BinOp)
                    and isinstance(src.op, (ast.Add, ast.Mult))
                    and target.id in (getattr(src.left, "id", None), getattr(src.right, "id", None))
                ):
                    bindings.updates[target.id] = OPERATORS[type(src.op)]
                if bindings.bind(
                    target.id,
                    loop,
                    getattr(src, "id", None),
                    addition,
                    recursive(src, bindings, name),
                ):
                    bindings.skip.add(src)
    elif isinstance(node, (ast.BinOp, ast.AugAssign)):
        left, right = (
            (node.left, node.right) if isinstance(node, ast.BinOp) else (node.target, node.value)
        )
        op = OPERATORS[type(node.op)]
        logic.operator(op, getattr(right, "value", None))
        if op in ("+", "*"):
            if loop and isinstance(node, ast.AugAssign) and isinstance(left, ast.Name):
                bindings.updates[left.id] = op
            a = recursive(left, bindings, name)
            b = recursive(right, bindings, name)
            if a and b and op == "+":
                logic.recursive_sum = True
            elif a != b:
                logic.reduction = op
        if isinstance(left, ast.Name) and isinstance(right, ast.Name):
            bindings.operands(op, left.id, right.id)
    elif isinstance(node, (ast.UnaryOp, ast.BoolOp)):
        logic.operator(OPERATORS.get(type(node.op), ""))
    elif isinstance(node, ast.Compare):
        left = node.left
        for op, right in zip(node.ops, node.comparators):
            symbol = OPERATORS[type(op)]
            logic.operator(symbol)
            if isinstance(left, ast.Name) and isinstance(right, ast.Name):
                bindings.operands(symbol, left.id, right.id)
            if (
                symbol in (">", ">=")
                and isinstance(left, ast.Subscript)
                and isinstance(right, ast.Subscript)
            ):
                logic.descending = True
            left = right
    elif isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        logic.number(node.value)
    elif isinstance(node, ast.Subscript):
        logic.event("slice" if isinstance(node.slice, ast.Slice) else "index")
    elif isinstance(node, ast.Attribute):
        logic.event("field")
    elif isinstance(node, ast.comprehension):
        logic.filters += len(node.ifs)
    elif isinstance(node, (ast.Yield, ast.YieldFrom, ast.Await)):
        logic.event("suspend")
    elif isinstance(node, (ast.Raise, ast.Assert)):
        logic.event("guard")
    elif isinstance(node, (ast.List, ast.Dict, ast.Set, ast.Tuple)):
        logic.event("group")


def describe(path, name, owner, body, kind):
    signature = hashlib.blake2s()
    v = Voice(
        path,
        name,
        getattr(owner, "lineno", body[0].lineno),
        getattr(owner, "end_lineno", body[-1].end_lineno),
        kind,
        b"",
    )
    bindings = Bindings(v.logic, parameters(owner))
    v.asynchronous = isinstance(owner, ast.AsyncFunctionDef)
    for node, depth, loop in walk_scope(body):
        if isinstance(node, (ast.Await, ast.AsyncFor, ast.AsyncWith)):
            v.asynchronous = True
        if node not in bindings.skip:
            expression(node, bindings, loop, name)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            signature.update(b"string")
        else:
            signature.update(type(node).__name__.encode())
            if isinstance(node, ast.Constant):
                signature.update(repr(node.value).encode())
        v.depth = max(v.depth, depth)
        if isinstance(node, LOOPS):
            v.loops += 1
            if v.loops == 1:
                names = {}
                for var, _, _ in walk_scope(getattr(node, "body", [node])):
                    if isinstance(var, ast.Name):
                        v.loop.append(names.setdefault(var.id, len(names)) % 2)
                        if len(v.loop) == 5:
                            break
        if isinstance(node, BRANCHES):
            v.branches += 1
        if isinstance(node, ast.Call):
            target = direct_target(node, bindings)
            if target:
                v.calls.append(target)
                if isinstance(node.func, ast.Name):
                    bindings.skip.add(node.func)
            if target == name and kind == "function":
                v.logic.event("recur")
                arg = node.args[0] if node.args else None
                value = (
                    getattr(arg.right, "value", None)
                    if isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Sub)
                    else None
                )
                v.logic.decrements += type(value) is int and value > 0
                v.answers.append(
                    value if type(value) is int and 1 <= value <= 3 else 1 + len(v.answers) % 2
                )
            else:
                v.logic.event("call", len(node.args) + len(node.keywords))
    bindings.finish()
    v.shape = signature.digest()
    return v


def literal_tokens(text, tree):
    if len(text.splitlines()) > 200 or any(
        isinstance(n, (ast.Import, ast.ImportFrom)) for n in ast.walk(tree)
    ):
        raise ValueError("Literal mode takes up to 200 lines with no import statements.")
    skip = {tokenize.ENCODING, tokenize.COMMENT, tokenize.NL, tokenize.ENDMARKER}
    values = [
        tok for tok in tokenize.generate_tokens(io.StringIO(text).readline) if tok.type not in skip
    ]
    if len(values) > 3000:
        raise ValueError("Choose a smaller algorithm for literal mode (3,000 tokens maximum).")
    return values


def analyze(files, literal=False):
    if not files or len(files) > MAX_FILES:
        raise ValueError(f"Select between 1 and {MAX_FILES} supported files.")
    if literal and (len(files) != 1 or not next(iter(files)).endswith(".py")):
        raise ValueError("Literal mode takes one Python file.")
    if sum(len(x.encode()) for x in files.values()) > MAX_BYTES:
        raise ValueError("Select at most 12 MiB of source.")
    voices, warnings, tokens = [], [], []
    signature = hashlib.blake2s()
    lines = functions = count = 0
    line_counts = {}
    for path, text in sorted(files.items()):
        try:
            if path.endswith(".py"):
                tree = ast.parse(text, filename=path)
            elif path.endswith(EXTENSIONS):
                from .languages import parse

                parsed = parse(path, text, warnings)
                tree = None
            else:
                raise ValueError(LANGUAGE_HINT)
        except (SyntaxError, ValueError, RecursionError, OverflowError) as exc:
            msg = f"{path} · line {getattr(exc, 'lineno', 1)} · {getattr(exc, 'msg', str(exc))}"
            if len(files) == 1:
                raise ValueError(msg) from exc
            warnings.append("Skipped " + msg)
            continue
        if literal:
            tokens = literal_tokens(text, tree)
        line_counts[path] = len(text.splitlines())
        lines += line_counts[path]
        count += 1
        signature.update(path.encode() + b"\0" + text.encode() + b"\0")
        if tree is None:
            functions += sum(v.kind == "function" for v in parsed)
            voices.extend(parsed)
            continue
        funcs = sorted(
            (n for n in ast.walk(tree) if isinstance(n, FUNCTIONS)), key=lambda n: n.lineno
        )
        functions += len(funcs)
        if funcs:
            voices.extend(describe(path, f.name, f, f.body, "function") for f in funcs)
        elif tree.body:
            voices.append(describe(path, Path(path).stem, tree, tree.body, "module"))
    if not voices:
        raise ValueError(warnings[0] if warnings else "Add at least one statement to hear it.")
    link_calls(voices)
    if not literal and len(voices) <= 3:
        # In a small study, play a caller before its helpers even when the
        # helper was declared first. Unrelated subjects keep source order.
        voices.sort(key=lambda v: bool(v.incoming))
    return Project(
        voices, lines, count, functions, signature.hexdigest(), warnings, tokens, line_counts
    )
