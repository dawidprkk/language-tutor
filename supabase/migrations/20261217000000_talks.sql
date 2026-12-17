-- One row per voice talk a student starts, so the daily talk limit can be counted.
-- The API writes this table as the owner; students may only read their own rows.
-- Language codes must match core/src/tutor_core/languages.py.

create table public.talks (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  target_language text not null check (target_language in ('en', 'de', 'es', 'pt-BR', 'pl')),
  level text not null check (level in ('A0', 'A1', 'A2', 'B1', 'B2', 'C1')),
  created_at timestamptz not null default now()
);

create index talks_user_id_created_at_idx on public.talks (user_id, created_at);

alter table public.talks enable row level security;

-- Local Supabase grants anon access to new tables by default; hosted does not.
-- Make both behave the same.
revoke all on public.talks from anon;

grant select on public.talks to authenticated;

create policy talks_select_own on public.talks
  for select to authenticated using (user_id = (select auth.uid()));
