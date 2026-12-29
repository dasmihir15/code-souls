unsigned long fib_at(unsigned n) {
    if (n < 2) return n;
    return fib_at(n - 1) + fib_at(n - 2);
}
