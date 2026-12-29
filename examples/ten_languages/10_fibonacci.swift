func value(_ index: Int) -> Int {
    guard index >= 2 else { return index }
    return value(index - 1) + value(index - 2)
}
