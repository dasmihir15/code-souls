"""A small shared vocabulary for Python AST and Tree-sitter expressions.

Keep both the balance of operations and a short, ordered trace. Counts alone
lose the difference between (a + b) * c and a + b * c. Names are used only
to resolve bindings while walking a scope, never as musical values.
"""

from collections import Counter
from dataclasses import dataclass, field
from math import isfinite

SPELLINGS = {
    "===": "==",
    "!==": "!=",
    "is": "==",
    "is not": "!=",
    "and": "&&",
    "or": "||",
    "not": "!",
    "in": "==",
    "not in": "!=",
    "@": "*",
    "++": "+",
    "--": "-",
}


@dataclass
class Logic:
    operations: Counter = field(default_factory=Counter)
    trace: list = field(default_factory=list)
    reversed_inputs: bool = False
    recursive_sum: bool = False
    reduction: str | None = None
    descending: bool = False
    halves: int = 0
    doubles: int = 0
    filters: int = 0
    decrements: int = 0
    feedback: bool = False

    def event(self, kind, value=0):
        self.operations[kind] += 1
        # Later operations still count, but a long function cannot fill
        # unbounded memory or overwhelm the shape of its opening.
        if len(self.trace) < 16:
            self.trace.append((kind, value))

    def operator(self, op, right=None):
        if op.endswith("=") and op not in ("==", "===", "!=", "!==", "<=", ">="):
            op = op[:-1]
        if not op:
            return
        self.halves += (op in ("/", "//") and right == 2) or (op == ">>" and right == 1)
        self.doubles += (op == "*" and right == 2) or (op == "<<" and right == 1)
        self.event(SPELLINGS.get(op, op))

    def number(self, value):
        # The size of a constant has a local, logarithmic effect on a phrase.
        if isinstance(value, float) and not isfinite(value):
            return
        size = min(8, abs(int(value)).bit_length())
        self.event("number", size)


class Bindings:
    """Parameter order and local reuse survive a consistent rename."""

    def __init__(self, logic, parameters):
        self.logic = logic
        self.params = {name: i for i, name in enumerate(parameters)}
        self.locals = {}
        self.aliases = {}
        self.copies = set()
        self.sums = []
        self.recursive_results = set()
        self.updates = {}
        self.results = set()
        self.skip = set()

    def slot(self, name):
        if name in self.params:
            return self.params[name]
        return self.aliases.get(name)

    def bind(self, target, loop, source=None, addition=None, recursive=False):
        """Follow simple copies and simultaneous state updates, within a single loop."""
        self.locals.setdefault(target, len(self.locals))
        self.aliases.pop(target, None)
        self.recursive_results.discard(target)
        if recursive:
            self.recursive_results.add(target)
        if loop is not None:
            if source is not None:
                self.copies.add((loop, target, source))
            if addition:
                self.sums.append((loop, target, *addition))
        elif source is not None and self.slot(source) is not None and target not in self.params:
            self.aliases[target] = self.slot(source)
            return True
        return False

    def operands(self, op, left, right):
        if op not in ("-", "/", "//", "%", "**", "<", ">", "<=", ">=", "<<", ">>"):
            return

        def position(name):
            slot = self.slot(name)
            if slot is not None:
                return (0, slot)
            if name in self.locals:
                return (1, self.locals[name])

        a, b = position(left), position(right)
        if a is not None and b is not None and a[0] == b[0] and a > b:
            self.logic.reversed_inputs = True

    def read(self, name):
        index = self.slot(name)
        if index is not None:
            self.logic.event("input", index)
        else:
            self.logic.event("local", self.locals.setdefault(name, len(self.locals)))

    def finish(self):
        reductions = {self.updates[result] for result in self.results if result in self.updates}
        if len(reductions) == 1:
            self.logic.reduction = reductions.pop()
        # One state must move to the other, and the sum must feed back
        # directly or through a temporary, all in the same loop.
        for loop, total, x, y in self.sums:
            for a, b in ((x, y), (y, x)):
                if (
                    a != b
                    and (loop, a, b) in self.copies
                    and (total == b or (loop, b, total) in self.copies)
                ):
                    self.logic.feedback = True
                    return


def resolved_calls(voices):
    """Prefer a unique definition in the same file. Leave ambiguous calls open.

    Resolve each snapshot separately so a Git history never quotes a
    function from a different revision.
    """
    local, global_ = {}, {}
    for v in voices:
        if v.kind == "function":
            key = (v.path, v.name)
            local[key] = None if key in local else v
            global_[v.name] = None if v.name in global_ else v
    for v in voices:
        for name in v.calls:
            target = local.get((v.path, name), global_.get(name))
            if target is not None and target is not v:
                yield v, target


def link_calls(voices):
    for v, target in resolved_calls(voices):
        target.incoming += 1
        if v.reply is None:
            v.reply = target
