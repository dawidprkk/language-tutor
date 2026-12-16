"use client";

import { useParams } from "next/navigation";
import { useMemo } from "react";
import { getAuthedApi } from "../../../lib/api-client";
import { sampleLessonActions } from "../../../lib/lesson-actions";
import { LessonView } from "./lesson-view";

export function SampleLesson() {
  const { language } = useParams<{ language: string }>();
  const actions = useMemo(() => sampleLessonActions(getAuthedApi(), language), [language]);
  return <LessonView actions={actions} sampleLanguage={language} />;
}
