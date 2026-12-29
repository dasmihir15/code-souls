def merge_sort(values):
    if len(values) < 2:
        return values
    split = len(values) // 2
    left = merge_sort(values[:split])
    right = merge_sort(values[split:])
    return merge(left, right)


def merge(left, right):
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        if left[i] <= right[j]:
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    return result + left[i:] + right[j:]
