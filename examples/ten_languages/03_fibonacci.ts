const term = (index: number): number =>
  index < 2 ? index : term(index - 1) + term(index - 2);
