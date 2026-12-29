def weave(items):
    size = len(items)
    if size <= 1:
        return items
    cut = size >> 1
    a, b = weave(items[:cut]), weave(items[cut:])
    out = []
    a.reverse()
    b.reverse()
    while a and b:
        source = a if a[-1] <= b[-1] else b
        out.append(source.pop())
    out.extend(reversed(a or b))
    return out
