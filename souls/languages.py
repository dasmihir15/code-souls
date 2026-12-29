"""Translate Tree-sitter syntax into the same musical vocabulary as Python."""

import hashlib
import importlib
import sys
from functools import lru_cache
from itertools import chain
from pathlib import Path

from .logic import Bindings
from .source import LANGUAGES, Voice
from .syntax import (
    ASSIGNMENTS,
    BRANCHES,
    CALLS,
    FUNCTIONS,
    IDS,
    IGNORE,
    LOOPS,
    NUMBERS,
    argument_list,
    assignments,
    callee,
    children,
    field,
    function_name,
    nodes,
    number,
    operands,
    operator,
    parameters,
    receivers,
    subscript,
    text,
    unwrap,
)

GRAMMARS = {
    "JavaScript": "javascript",
    "TypeScript": "typescript",
    "Rust": "rust",
    "Go": "go",
    "Java": "java",
    "C": "c",
    "C++": "cpp",
    "C#": "c_sharp",
    "Swift": "swift",
}


class MissingGrammar(RuntimeError):
    """A non-Python language needs a parser that has not been installed."""


@lru_cache
def grammar(ext):
    local = str(Path(__file__).resolve().parents[1] / ".build/grammars")
    if local not in sys.path:
        sys.path.append(local)
    language = LANGUAGES[ext]
    try:
        from tree_sitter import Language

        package = importlib.import_module("tree_sitter_" + GRAMMARS[language])
        entry = {".ts": "language_typescript", ".tsx": "language_tsx"}.get(ext, "language")
        return Language(getattr(package, entry)())
    except ImportError as exc:
        raise MissingGrammar(
            f"Install the optional parsers in requirements.txt to read {language}."
        ) from exc


class Scope(Bindings):
    def __init__(self, voice, owner):
        super().__init__(voice.logic, parameters(owner))
        self.receivers = receivers(owner)
        self.voice = voice

    def direct_target(self, node):
        receiver, fn = callee(node)
        if not fn or subscript(node):
            return None
        if receiver and text(receiver) not in self.receivers:
            return None
        if not receiver and self.slot(text(fn)) is not None:
            return None
        return text(fn)

    def recursive(self, node):
        if not node:
            return False
        if node.type in IDS:
            return text(node) in self.recursive_results
        return node.type in CALLS and self.direct_target(node) == self.voice.name

    def call(self, node):
        v = self.voice
        args = children(argument_list(node))
        target = self.direct_target(node)
        if target:
            v.calls.append(target)
            self.skip.add(callee(node)[1])
        if target == v.name and v.kind == "function":
            self.logic.event("recur")
            arg = unwrap(args[0]) if args else None
            value = number(operands(arg)[1]) if arg and operator(arg) == "-" else None
            self.logic.decrements += type(value) is int and value > 0
            v.answers.append(
                value if type(value) is int and 1 <= value <= 3 else 1 + len(v.answers) % 2
            )
        else:
            self.logic.event("call", len(args))

    def assignment(self, node, loop):
        for target, value in assignments(node):
            if target.type not in IDS:
                continue
            self.skip.add(target)
            op = operator(value)
            a, b = operands(value)
            addition = None
            if op == "+" and a and b and a.type in IDS and b.type in IDS:
                addition = text(a), text(b)
            if (
                loop
                and op in ("+", "*")
                and any(part and part.type in IDS and text(part) == text(target) for part in (a, b))
            ):
                self.updates[text(target)] = op
            source = text(value) if value.type in IDS else None
            if self.bind(text(target), loop, source, addition, self.recursive(value)):
                self.skip.add(value)

    def operation(self, node, op, loop):
        left, right = operands(node)
        if node.type == "unary_expression" and op == "-":
            op = "neg"
        self.logic.operator(op, number(right))
        if op in ("+", "*"):
            a, b = self.recursive(left), self.recursive(right)
            if a and b and op == "+":
                self.logic.recursive_sum = True
            elif a != b:
                self.logic.reduction = op
        if loop and op in ("+=", "*=") and left and left.type in IDS:
            self.updates[text(left)] = op[0]
        if left and right:
            if op in (">", ">=") and subscript(left) and subscript(right):
                self.logic.descending = True
            if left.type in IDS and right.type in IDS:
                self.operands(op, text(left), text(right))

    def expression(self, node, loop):
        kind = node.type
        if kind in NUMBERS:
            value = number(node)
            if value is not None:
                self.logic.number(value)
        elif kind in IDS:
            if node not in self.skip:
                self.read(text(node))
        elif kind in ("return_statement", "return_expression", "control_transfer_statement"):
            for child in children(node):
                value = unwrap(child)
                if value.type in IDS:
                    self.results.add(text(value))
        elif kind in ASSIGNMENTS:
            self.assignment(node, loop)
        elif subscript(node):
            self.logic.event(
                "slice"
                if any(c.type == "range_expression" for c in node.named_children)
                else "index"
            )
        elif kind in CALLS:
            self.call(node)
        elif kind in (
            "field_expression",
            "member_expression",
            "member_access_expression",
            "field_access",
            "selector_expression",
            "navigation_expression",
        ):
            self.logic.event("field")
        elif kind in ("await_expression", "yield_expression"):
            self.logic.event("suspend")
        elif kind in ("throw_statement", "try_expression"):
            self.logic.event("guard")
        elif kind in ("array", "array_expression", "object", "tuple_expression"):
            self.logic.event("group")
        elif kind == "arguments":
            self.logic.filters += sum(
                c.type in ("arrow_function", "closure_expression") for c in node.named_children
            )


def inspect_scope(path, owner, name, body, kind, language, *, fragments=None):
    first, last = (fragments[0], fragments[-1]) if fragments else (owner, owner)
    line = first.start_point.row + 1
    # Tree-sitter uses exclusive end points. Column zero after a newline
    # belongs to the following line, which can be past the end of the file.
    end = last.end_point
    final_line = max(line, end.row + int(end.column > 0))
    v = Voice(path, name, line, final_line, kind, b"", language=language)
    bindings = Scope(v, owner)
    v.asynchronous = any(c.type in ("async", "async_modifier") for c in owner.children)
    if body.type == "block" and body.named_child_count:
        tail = body.named_child(body.named_child_count - 1)
        if tail.type in IDS:
            bindings.results.add(text(tail))
    digest = hashlib.blake2s()
    walk = chain.from_iterable(nodes(part, True) for part in fragments or (body,))
    for node, depth, loop in walk:
        if node.type in (
            "await_expression",
            "go_statement",
            "select_statement",
            "async_block",
            "receive_statement",
            "send_statement",
            "async_let_declaration",
        ):
            v.asynchronous = True
        digest.update(node.type.encode())
        op = operator(node)
        if op:
            bindings.operation(node, op, loop)
            digest.update(op.encode())
        bindings.expression(node, loop)
        if node.type in NUMBERS:
            digest.update(node.text)
        v.depth = max(v.depth, depth)
        if node.type in LOOPS:
            v.loops += 1
            if v.loops == 1:
                seen = {}
                for item, _, _ in nodes(field(node, "body") or node, True):
                    if item.type in IDS:
                        v.loop.append(seen.setdefault(text(item), len(seen)) % 2)
                        if len(v.loop) == 5:
                            break
        if node.type in BRANCHES:
            v.branches += 1
    bindings.finish()
    v.shape = digest.digest()
    return v


def complete_fragments(root):
    """Recover intact syntax in macro-heavy headers and top-level test blocks.

    Only take the outermost intact statement or declaration so that nested
    operations are counted once. A lone include or stray token is insufficient.
    """
    units = {
        "declaration",
        "alias_declaration",
        "template_declaration",
        "field_declaration",
        "compound_statement",
        "expression_statement",
        "preproc_def",
        "preproc_function_def",
        "static_assert_declaration",
        "type_definition",
        "return_statement",
        "struct_specifier",
        "class_specifier",
        "enum_specifier",
        "namespace_definition",
    }
    stack = [root]
    while stack:
        node = stack.pop()
        if node.type in units and not node.has_error:
            yield node
        elif node.type not in IGNORE:
            stack.extend(reversed(node.named_children))


def cpp_header(root):
    # C's error recovery can also read a namespace as a function with a bare
    # declarator and no parameters. Ask the C++ grammar to resolve that case.
    return root.has_error or any(
        n.type == "function_definition" and text(field(n, "type")) in ("namespace", "class")
        for n, _, _ in nodes(root)
    )


def parse(path, source, warnings=None):
    ext = Path(path).suffix
    language = grammar(ext)
    from tree_sitter import Parser

    raw = source.encode()
    root = Parser(language).parse(raw).root_node
    if ext == ".h" and cpp_header(root):
        # Header suffixes are shared. Use C for ambiguous, C-compatible code.
        cpp = Parser(grammar(".cpp")).parse(raw).root_node
        if not cpp.has_error:
            root, ext = cpp, ".cpp"
    # C libraries often use annotations supplied by another header. Never
    # expand includes or run a preprocessor. Keep only complete syntax trees
    # in those files, and report that the score has partial coverage.
    partial = (
        root.has_error
        and LANGUAGES[ext] in {"C", "C++"}
        and any(n.type.startswith("preproc_") for n, _, _ in nodes(root))
    )
    voices = []
    if not root.has_error or partial:
        for fn, _, _ in nodes(root):
            if fn.type not in FUNCTIONS or fn.has_error:
                continue
            name, body = function_name(fn), field(fn, "body")
            if name and body:
                voices.append(
                    inspect_scope(path, fn, text(name)[:100], body, "function", LANGUAGES[ext])
                )
    if root.has_error:
        fragments = list(complete_fragments(root)) if partial and not voices else []
        if fragments:
            voices.append(
                inspect_scope(
                    path, root, Path(path).stem, root, "module", LANGUAGES[ext], fragments=fragments
                )
            )
        if not voices:
            bad = next((n for n, _, _ in nodes(root) if n.is_error or n.is_missing), root)
            raise SyntaxError("Could not parse source", (path, bad.start_point.row + 1, 1, ""))
        if warnings is not None:
            count = len(fragments or voices)
            unit = "fragment" if fragments else "function"
            if count != 1:
                unit += "s"
            warnings.append(
                f"{path} · Partial {LANGUAGES[ext]} parse. Kept {count} complete {unit}."
            )
    if not voices and any(child.type not in IGNORE for child in root.named_children):
        voices.append(inspect_scope(path, root, Path(path).stem, root, "module", LANGUAGES[ext]))
    return voices
