// Predictions stay fixed. Recompute the paired mean after omitting each person's whole record.
export function participantSensitivity(bouts) {
  const groups = new Map();
  for (const {person, y_true, ensemble, apple_raw} of bouts) {
    if (!person || ![y_true, ensemble, apple_raw].every(Number.isFinite)) {
      throw new Error("A paired bout needs a participant and three finite totals.");
    }
    const gap = Math.abs(apple_raw - y_true) - Math.abs(ensemble - y_true);
    const group = groups.get(person) ?? {sum: 0, count: 0};
    group.sum += gap;
    group.count++;
    groups.set(person, group);
  }
  const n = groups.size;
  if (n < 2) throw new Error("At least two participants are needed to omit one.");
  const paired = [...groups].map(([person, g]) => ({person, gap: g.sum / g.count}));
  const total = paired.reduce((sum, row) => sum + row.gap, 0);
  const omitted = paired.map(({person, gap}) => ({person, mean: (total - gap) / (n - 1)}));
  return {
    n,
    mean: total / n,
    low: Math.min(...omitted.map(row => row.mean)),
    high: Math.max(...omitted.map(row => row.mean)),
    positive: omitted.filter(row => row.mean > 0).length,
    omitted,
  };
}
