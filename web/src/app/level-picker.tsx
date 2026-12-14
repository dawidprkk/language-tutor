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
      className="field"
    >
      {LEVELS.map((l) => (
        <option key={l.value} value={l.value}>
          {l.label}
        </option>
      ))}
    </select>
  );
}
