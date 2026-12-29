constexpr unsigned long nth(unsigned n) {
    return n < 2 ? n : nth(n - 1) + nth(n - 2);
}
