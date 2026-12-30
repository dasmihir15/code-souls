"""Plan symphonies by package and static call graph, with an explicit musical budget."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from math import log, log2, sqrt

from .logic import resolved_calls
from .modules import parts
from .themes import Setting

# Time in seconds. Interpolate in log space, then close on a whole phrase.
DURATION = (
    (1, 25),
    (100, 45),
    (1000, 90),
    (5000, 165),
    (10000, 210),
    (50000, 315),
    (100000, 375),
    (500000, 450),
    (1000000, 480),
)


def phrase_count(lines, bpm):
    seconds = DURATION[-1][1]
    for (low, a), (high, b) in zip(DURATION, DURATION[1:]):
        if lines <= high:
            seconds = a + (b - a) * log(max(lines, 1) / low, high / low)
            break
    # The slowest alternative band (blues) plays at 96. Leave room for
    # two closing bars and the room decay in every full-length arrangement.
    limit = int((480 - 3) * min(96, bpm) / 480) - 1
    return max(4, min(limit, round((seconds - 3) * bpm / 480) - 1))


def character(voices):
    """Use proportions, so adding copies does not make a project more intense."""
    n = len(voices)
    traits = Counter()
    for v in voices:
        ops = v.logic.operations
        traits["iteration"] += bool(v.loops)
        traits["branches"] += bool(v.branches)
        traits["nested"] += v.depth >= 2
        traits["calls"] += bool(v.calls)
        traits["math"] += any(ops[k] for k in ("+", "-", "*", "/", "%"))
        traits["bits"] += any(ops[k] for k in ("<<", ">>", "&", "|", "^"))
        traits["index"] += bool(ops["index"] or ops["slice"])
        traits["guards"] += bool(ops["guard"])
        traits["async"] += v.asynchronous
    r = {k: v / n for k, v in traits.items()}
    pulse = 42 * r["iteration"] + 36 * r["bits"] + 19 * r["math"]
    space = 44 * r["async"] + 14 * r["guards"] + 12 * r["nested"]
    # Busy sections already articulate more notes. Compress the tempo range
    # so they still have space to sing. Explicit BPM overrides bypass this.
    tempo = 82 + round(0.55 * (pulse - space + 5 * r["branches"]))
    bpm = max(72, min(98, tempo))
    color = 7 * r["calls"] - 8 * r["branches"] + 10 * r["bits"] - 12 * r["index"]
    shift = max(-4, min(5, round(color - 4 * r["guards"] + 7 * r["async"] - 1)))
    quality = "major" if r["bits"] + r["calls"] > r["branches"] + 0.30 else "minor"
    form = round(8 * r["calls"] + 7 * r["nested"] + 6 * r["index"])
    return Setting(bpm, shift, form, quality), {k: round(x * 100, 2) for k, x in r.items()}


def texture(traits):
    # Ordered musical responses to the strongest traits of this package.
    if traits["async"] >= 1:
        return "Counterpoint"
    if traits["iteration"] >= 20:
        return "Ostinato"
    if traits["bits"] >= 8 or traits["index"] >= 16:
        return "Toccata"
    if traits["guards"] >= 16:
        return "Nocturne"
    if traits["math"] >= 24:
        return "Étude"
    if traits["calls"] >= 50:
        return "Antiphony"
    return "Chamber"


@dataclass
class Phrase:
    lead: object
    section: str
    color: str
    family: int
    group: list = field(default_factory=list)
    background: list = field(default_factory=list)
    reply: object = None
    relation: str = ""


class Graph:
    """Use only unambiguous calls in the primary code for ranking and quotations."""

    def __init__(self, voices):
        self.out = defaultdict(list)
        self.callers = defaultdict(list)
        self.reach = Counter()
        self.degree = Counter()
        self.ambiguous = Counter((v.path, v.name) for v in voices if v.kind == "function")
        edges = set()
        for src, dst in resolved_calls(voices):
            edge = id(src), id(dst)
            if edge in edges:
                continue
            edges.add(edge)
            self.out[id(src)].append(dst)
            self.callers[id(dst)].append(src)
            self.reach[id(dst)] += 2 if src.path != dst.path else 1
            self.degree[dst.path] += 1
            self.degree[src.path] += 1

    def priority(self, v):
        importance = 2.5 * log2(1 + self.reach[id(v)])
        effects = log2(1 + min(20, v.branches + 2 * v.loops + v.depth))
        links = log2(1 + len(self.out[id(v)]))
        return 1 + importance + effects + links + v.asynchronous + self.recursive(v)

    def recursive(self, v):
        # A call to a same-named overload is insufficient evidence of recursion.
        return bool(v.answers) and self.ambiguous[v.path, v.name] == 1

    def leaders(self, voices, count):
        """Rotate files and contours while following actual calls when possible."""
        scores = [(v, self.priority(v)) for v in voices]
        files, shapes, played = Counter(), Counter(), set()
        result = []
        following = set()
        for i in range(count):
            if len(played) == len(voices):
                played.clear()

            def weight(item):
                v, base = item
                related = 2 if id(v) in following else 0
                return (base + related) / sqrt(1 + files[v.path] + 2 * shapes[v.theme.steps])

            v, _ = max((item for item in scores if id(item[0]) not in played), key=weight)
            result.append(v)
            played.add(id(v))
            files[v.path] += 1
            shapes[v.theme.steps] += 1
            following = {id(w) for w in self.out[id(v)]}
        return result

    def respond(self, phrase):
        voice = phrase.lead
        targets = self.out[id(voice)]
        if targets:
            phrase.reply = max(targets, key=lambda v: self.reach[id(v)])
            phrase.relation = "Shared call" if len(self.callers[id(phrase.reply)]) > 1 else "Call"
        elif self.callers[id(voice)]:
            phrase.reply = max(self.callers[id(voice)], key=self.priority)
            phrase.relation = "Caller"
        elif not self.recursive(voice):
            phrase.reply = next((v for v in phrase.group if v is not voice), None)
            if phrase.reply:
                phrase.relation = "Ensemble"


def distribute(voices, phrases, graph, background=False):
    """Give each scope a place in a phrase, favouring a lead it calls or shares a file with."""
    leads = defaultdict(list)
    files = defaultdict(list)
    for i, p in enumerate(phrases):
        leads[id(p.lead)].append(i)
        files[p.lead.path].append(i)
    loads = Counter()
    for v in voices:
        options = leads.get(id(v))
        if not options and not background:
            options = [i for dest in graph.out[id(v)] for i in leads.get(id(dest), ())]
        if not options:
            options = files.get(v.path)
        if options:
            pos = min(options, key=lambda i: loads[i])
        else:
            pos = min(range(len(phrases)), key=lambda i: loads[i])
        loads[pos] += 1
        group = phrases[pos].background if background else phrases[pos].group
        group.append(v)


def plan(project, override=None, bpm=None, part=None):
    sections = [part] if part else parts(project.line_counts)
    by_file = defaultdict(list)
    for v in project.voices:
        by_file[v.path].append(v)
    packages = [(s, [v for f in s.paths for v in by_file[f]]) for s in sections]
    packages = [(s, vs) for s, vs in packages if vs]
    main = [(s, vs) for s, vs in packages if s.role == "Source"] or packages
    backing = (
        [v for s, vs in packages if s.role != "Source" for v in vs] if main != packages else []
    )
    voices = [v for _, vs in main for v in vs]
    graph = Graph(voices)
    home, traits = character(voices)
    home = override or home
    total = phrase_count(project.lines, bpm or home.bpm)

    # A central module opens. Give smaller modules a floor and spread spare
    # phrases by square-root weight so large packages cannot monopolise the score.
    def weight(pair):
        section, group = pair
        links = sum(graph.degree[f] for f in section.paths)
        return sqrt(len(group) + section.lines / 100 + 2 * links)

    main.sort(
        key=lambda pair: (pair[0].title not in ("Supporting files", "Other modules"), weight(pair)),
        reverse=True,
    )
    included = main[:total]
    weights = [weight(item) for item in included]
    slots = [1] * len(included)
    for _ in range(total - len(slots)):
        available = [i for i, (_, vs) in enumerate(included) if slots[i] < len(vs)]
        slots[max(available or range(len(slots)), key=lambda i: weights[i] / (slots[i] + 0.5))] += 1
    phrases = []
    for i, ((section, vs), count) in enumerate(zip(included, slots)):
        color = texture(character(vs)[1])
        block = [Phrase(v, section.title, color, i) for v in graph.leaders(vs, count)]
        distribute(vs, block, graph)
        phrases.extend(block)
    if len(main) > total:
        distribute([v for s, vs in main[total:] for v in vs], phrases, graph)
    if backing:
        distribute(backing, phrases, graph, background=True)
    for p in phrases:
        graph.respond(p)
    summary = dict(
        voices=len(project.voices),
        primaryVoices=len(voices),
        links=sum(map(len, graph.out.values())),
        sections=len(main),
        traits=traits,
        character=texture(traits),
        roles={
            r: sum(len(vs) for s, vs in packages if s.role == r)
            for r in dict.fromkeys(s.role for s, _ in packages)
        },
        distinctLeads=len({id(p.lead) for p in phrases}),
    )
    return home, phrases, graph, summary
