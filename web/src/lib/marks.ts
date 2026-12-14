// Marks are a set of token indexes the learner flagged as unknown.
export function toggleMark(marks: ReadonlySet<number>, index: number): Set<number> {
  const next = new Set(marks);
  if (!next.delete(index)) next.add(index);
  return next;
}
