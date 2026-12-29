def order(values):
    if len(values) < 2:
        return values
    pivot = values[len(values) // 2]
    smaller = [x for x in values if x < pivot]
    equal = [x for x in values if x == pivot]
    larger = [x for x in values if x > pivot]
    return order(smaller) + equal + order(larger)
