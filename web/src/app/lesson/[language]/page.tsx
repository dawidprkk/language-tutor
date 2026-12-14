import { Suspense } from "react";
import { LessonView } from "./lesson-view";

export default function LessonPage() {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-muted">Loading lesson…</p>}>
      <LessonView />
    </Suspense>
  );
}
