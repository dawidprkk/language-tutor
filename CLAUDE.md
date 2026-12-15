# Language Tutor

A voice language tutor. You talk to it. It corrects you, remembers your mistakes and brings weak words back later.

Monorepo:
- `web/`: Next.js 16 (App Router, TypeScript, Tailwind). The web UI.
- `api/`: Python FastAPI backend for the web and (later) mobile apps.
- `core/`: Python package with the shared business logic (lessons, lemmas, scheduling). Used by `api/` and `agent/`.
- `agent/`: Python 3.12 voice agent. It will run on LiveKit Agents.

**All business logic goes in `core/`.** `api/` and `agent/` stay thin. `web/` only renders screens and calls the API. Never put business logic in Next.js server code.

## Commands

Web commands run from `web/`. Python commands run from the **repo root**: `agent/`, `core/` and `api/` form one uv workspace with one lockfile.

| Task | Web (in `web/`) | Python (from repo root) |
|---|---|---|
| Install | `npm ci` | `uv sync --all-packages` |
| Test | `npm test` | `uv run pytest -q` |
| Lint | `npm run lint` | `uv run ruff check .` |
| Format check | – | `uv run ruff format --check .` |
| Type check | `npm run typecheck` | – |
| Build | `npm run build` | – |
| Dev server | `npm run dev` | `uv run uvicorn tutor_api.main:app --reload` |

Add a Python dependency to one package: `uv add --package tutor-core <name>` (or `tutor-api`, `tutor-agent`).

A task is done only when every check for the folders you touched passes. CI (`.github/workflows/ci.yml`) runs all of them.

## Rules

- Write a test for every behavior change. Web tests sit next to the code as `*.test.ts`. Python tests go in each package's `tests/` folder (`core/tests/`, `api/tests/`, `agent/tests/`).
- Keep PRs small: one issue = one PR.
- Never commit secrets. Add new env variables to `.env.example` with an empty value.
- Add dependencies with `npm install` (web) or `uv add --package <pkg>` (Python), so the lockfiles stay in sync.
- Do not edit `.github/workflows/` or this file in an agent PR.

## Web notes

- Next.js 16 has breaking changes compared to older versions. Read `web/AGENTS.md` and the docs in `web/node_modules/next/dist/docs/` before writing Next.js code.
- Small UI helpers (formatting, constants) go in `web/src/lib/`. Business logic belongs in `core/`, behind the API. Keep components thin.

## Agent notes

- Prompts live in `agent/src/tutor_agent/prompts.py`.
- Student levels use the CEFR scale, from A0 (total beginner) to C1 (advanced). `Level` lives in `core/src/tutor_core/levels.py`. A0–A2 count as beginners (`is_beginner`). Import it from `tutor_core.levels`; don't define levels anywhere else.

## Database notes

- The schema lives in `supabase/migrations/` as plain SQL. Create a file with `npx supabase migration new <name>` (name pattern `<timestamp>_<name>.sql`). Never edit a migration that is already on `main`; add a new one.
- Start the local database with `npx supabase db start` (needs Docker). It applies all migrations. Connection: `DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres`.
- CI starts the same database before `pytest` and sets `DATABASE_URL`. Tests that need the database should skip when `DATABASE_URL` is not set, so local runs without Docker still pass.
- If the only thing you could not run is the database tests, open a normal PR, not a draft, and say so in the PR body. CI runs them against a real database, and the PR can't merge if they fail.
- The database is Supabase Postgres: `auth.users`, `auth.uid()` and the `anon` / `authenticated` roles exist. Reference users with `auth.users(id)`. Enable RLS on every new table and write its policies in the same migration.

## Known pitfalls

<Add a line here each time an agent makes the same mistake twice.>
