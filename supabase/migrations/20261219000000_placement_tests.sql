-- Working state of a placement test that is still running (and finished ones).
-- `items` holds texts, questions, expected answers and the student's answers.
-- Students must never read it through the Data API: only the API touches this
-- table, as the owner. placement_results stays the record of finished tests.
-- Language codes must match core/src/tutor_core/languages.py.

create table public.placement_tests (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  target_language text not null check (target_language in ('en', 'de', 'es', 'pt-BR', 'pl')),
  items jsonb not null default '[]',
  result_level text check (result_level in ('A0', 'A1', 'A2', 'B1', 'B2', 'C1')),
  created_at timestamptz not null default now(),
  finished_at timestamptz
);

create index placement_tests_user_id_idx on public.placement_tests (user_id, created_at);

alter table public.placement_tests enable row level security;

-- Local Supabase grants access to new tables by default; hosted does not.
-- Remove it for both roles. No policy on purpose.
revoke all on public.placement_tests from anon;
revoke all on public.placement_tests from authenticated;
