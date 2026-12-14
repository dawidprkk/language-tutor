type ProfileLike = { native_language: string | null };

// A user must onboard when they have no native language or no enrollment yet.
export function needsOnboarding(profile: ProfileLike, enrollments: readonly unknown[]): boolean {
  return !profile.native_language || enrollments.length === 0;
}

// Returns an error message, or null when the choice can be saved.
export function validateChoice(native: string, target: string): string | null {
  if (!native) return "Pick your native language.";
  if (!target) return "Pick a language to learn.";
  if (native === target) return "Your target language must differ from your native language.";
  return null;
}
