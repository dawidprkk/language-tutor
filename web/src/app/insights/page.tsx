import { Suspense } from "react";
import { InsightsView } from "./insights-view";

export default function InsightsPage() {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-muted">Loading insights…</p>}>
      <InsightsView />
    </Suspense>
  );
}
