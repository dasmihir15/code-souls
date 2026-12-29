"""Range scan over a sorted table of key/value pairs."""


def prepare(rows, low):
    left, right = 0, len(rows)
    while left < right:
        mid = (left + right) // 2
        if rows[mid][0] < low:
            left = mid + 1
        else:
            right = mid
    return left


def step(rows, pos, high):
    values = []
    while pos < len(rows) and rows[pos][0] <= high:
        values.append(rows[pos][1])
        pos += 1
    return values


def finish(values):
    return len(values), sum(values)


def run(rows, low, high):
    return finish(step(rows, prepare(rows, low), high))
