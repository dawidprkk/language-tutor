const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isValidEmail(value: string): boolean {
  return EMAIL_RE.test(value.trim());
}

// Where the magic link sends the user back to.
export function buildRedirectUrl(origin: string): string {
  return `${origin.replace(/\/+$/, "")}/`;
}
