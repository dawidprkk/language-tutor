import { Suspense } from "react";
import { PlacementTest } from "./placement-test";

export default function PlacementPage() {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-muted">Loading…</p>}>
      <PlacementTest />
    </Suspense>
  );
}
