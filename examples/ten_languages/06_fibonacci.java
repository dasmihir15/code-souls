final class Fibonacci {
    static long at(int index) {
        if (index < 2) return index;
        return at(index - 1) + at(index - 2);
    }
}
