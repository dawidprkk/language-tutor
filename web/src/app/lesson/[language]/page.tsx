import { Suspense } from "react";
import { SampleLesson } from "./sample-lesson";

export default function LessonPage() {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-muted">Loading lesson…</p>}>
      <SampleLesson />
    </Suspense>
  );
}
