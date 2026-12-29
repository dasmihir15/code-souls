static class Series
{
    public static long Number(int n) =>
        n < 2 ? n : Number(n - 1) + Number(n - 2);
}
