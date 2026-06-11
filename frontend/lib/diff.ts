// Minimal word-level diff (LCS) for the policy pull-request before/after view.
// No dependencies.

export type DiffPart = { text: string; type: "same" | "add" | "del" };

function tokenize(s: string): string[] {
  // Keep words and whitespace as separate tokens so spacing is preserved.
  return (s || "").match(/\s+|[^\s]+/g) || [];
}

export function wordDiff(before: string, after: string): { before: DiffPart[]; after: DiffPart[] } {
  const a = tokenize(before);
  const b = tokenize(after);
  const n = a.length;
  const m = b.length;

  // LCS dynamic-programming table.
  const width = m + 1;
  const dp = new Uint32Array((n + 1) * width);
  const index = (row: number, col: number) => row * width + col;
  const score = (row: number, col: number) => dp.at(index(row, col)) ?? 0;
  const setScore = (row: number, col: number, value: number) => {
    dp.set([value], index(row, col));
  };

  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      const beforeToken = a.at(i);
      const afterToken = b.at(j);
      setScore(
        i,
        j,
        beforeToken === afterToken
          ? score(i + 1, j + 1) + 1
          : Math.max(score(i + 1, j), score(i, j + 1)),
      );
    }
  }

  const beforeParts: DiffPart[] = [];
  const afterParts: DiffPart[] = [];
  let i = 0;
  let j = 0;
  const pushB = (t: string, type: DiffPart["type"]) => beforeParts.push({ text: t, type });
  const pushA = (t: string, type: DiffPart["type"]) => afterParts.push({ text: t, type });

  while (i < n && j < m) {
    const beforeToken = a.at(i) ?? "";
    const afterToken = b.at(j) ?? "";
    if (beforeToken === afterToken) {
      pushB(beforeToken, "same");
      pushA(afterToken, "same");
      i++;
      j++;
    } else if (score(i + 1, j) >= score(i, j + 1)) {
      pushB(beforeToken, "del");
      i++;
    } else {
      pushA(afterToken, "add");
      j++;
    }
  }
  while (i < n) {
    pushB(a.at(i) ?? "", "del");
    i++;
  }
  while (j < m) {
    pushA(b.at(j) ?? "", "add");
    j++;
  }

  return { before: beforeParts, after: afterParts };
}
