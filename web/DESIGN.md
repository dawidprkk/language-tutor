# Design: a quiet reading room

The product is about reading short stories and noticing words. It should feel like a good book or a reading app, not a SaaS dashboard. Follow this file for every new screen.

## Type

- **Serif** (Literata, `font-serif`): headings, story text, language names on cards.
- **Sans** (Geist, `font-sans`, the default): all UI text.
- Story text uses the `.story` class: about 21px, line height 1.7, max `65ch` per line.

## Color tokens

Defined as CSS variables in `src/app/globals.css` (light, with a dark override under `prefers-color-scheme`) and exposed to Tailwind through `@theme`. Use the Tailwind names (`bg-background`, `text-muted`, `border-border`, `text-danger`, ...). Never write hex colors in components.

| Token | Light | Dark | Use |
|---|---|---|---|
| `background` | `#faf7f2` | `#141210` | page |
| `foreground` | `#1f1b16` | `#f2ece0` | text |
| `muted` | `#5e564b` | `#b5ab9b` | secondary text |
| `surface` | `#f2ede4` | `#1d1a16` | hover backgrounds |
| `border` | `#d9d1c3` | `#3a342c` | thin borders |
| `accent` | `#f2c14e` | `#e8b93a` | primary button (the one accent) |
| `mark` | `#f6e08a` | `#5c4a12` | marked words (highlighter) |
| `danger` | `#a62b1f` | `#f08b7e` | errors |
| `ring` | `#8a5a00` | `#e8b93a` | focus ring |

Text pairs meet WCAG AA in both themes. Keep it that way when changing a value.

Other tokens: `rounded-control` (inputs, buttons), `rounded-card` (cards), `rounded-pill`, `--measure` (65ch).

## Components

Shared classes live in `globals.css` (`@layer components`):

- `.btn-primary`: accent fill. One per view.
- `.btn-secondary`: quiet, thin border.
- `.field`: inputs and selects.
- `.pill`: small outlined label, e.g. `A1 · Beginner` (`levelPill()` in `src/lib/levels.ts`).
- `.link-quiet`: muted underlined link.
- `.story` and `.word`: story text and tappable words. A marked word (`aria-pressed="true"`) gets a soft `mark` background, like a highlighter. Never a blue link.
- Language cards: native name large (serif), English name small and muted, level as a pill. Thin border, generous padding.

## Don't

Gradients, glows, glassmorphism, emojis as icons, flags (flags are countries, not languages).

## Motion and accessibility

- Only small hover and focus transitions (150ms). They are turned off under `prefers-reduced-motion`.
- Every interactive element shows a visible focus ring (global `:focus-visible` rule).
