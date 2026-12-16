"use client";

import { useParams } from "next/navigation";
import { useMemo } from "react";
import { getAuthedApi } from "../../../lib/api-client";
import { storyLessonActions } from "../../../lib/lesson-actions";
import { LessonView } from "../../lesson/[language]/lesson-view";

export function StoryLesson() {
  const { id } = useParams<{ id: string }>();
  const actions = useMemo(() => storyLessonActions(getAuthedApi(), id), [id]);
  return <LessonView actions={actions} />;
}
