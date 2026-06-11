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
  const dp: number[][] = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }

  const beforeParts: DiffPart[] = [];
  const afterParts: DiffPart[] = [];
  let i = 0;
  let j = 0;
  const pushB = (t: string, type: DiffPart["type"]) => beforeParts.push({ text: t, type });
  const pushA = (t: string, type: DiffPart["type"]) => afterParts.push({ text: t, type });

  while (i < n && j < m) {
    if (a[i] === b[j]) {
      pushB(a[i], "same");
      pushA(b[j], "same");
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      pushB(a[i], "del");
      i++;
    } else {
      pushA(b[j], "add");
      j++;
    }
  }
  while (i < n) pushB(a[i++], "del");
  while (j < m) pushA(b[j++], "add");

  return { before: beforeParts, after: afterParts };
}
