"use client";

import { LEVELS } from "../lib/levels";

export function LevelPicker({
  id,
  value,
  onChange,
}: {
  id: string;
  value: string;
  onChange: (level: string) => void;
}) {
  return (
    <select
      id={id}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="rounded border border-neutral-300 px-3 py-2"
    >
      {LEVELS.map((l) => (
        <option key={l.value} value={l.value}>
          {l.label}
        </option>
      ))}
    </select>
  );
}
