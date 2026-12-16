import { Suspense } from "react";
import { StoryLesson } from "./story-lesson";

export default function StoryPage() {
  return (
    <Suspense fallback={<p className="p-8 text-sm text-muted">Loading story…</p>}>
      <StoryLesson />
    </Suspense>
  );
}
