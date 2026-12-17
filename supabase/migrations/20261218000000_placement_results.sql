-- One row per finished placement test, with every answer kept as asked.
-- The API writes this table as the owner; students may only read their own rows.
-- Language codes must match core/src/tutor_core/languages.py.

create table public.placement_results (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  target_language text not null check (target_language in ('en', 'de', 'es', 'pt-BR', 'pl')),
  answers jsonb not null,
  result_level text not null check (result_level in ('A0', 'A1', 'A2', 'B1', 'B2', 'C1')),
  created_at timestamptz not null default now()
);

create index placement_results_user_id_idx on public.placement_results (user_id, created_at);

alter table public.placement_results enable row level security;

-- Local Supabase grants anon access to new tables by default; hosted does not.
-- Make both behave the same.
revoke all on public.placement_results from anon;

grant select on public.placement_results to authenticated;

create policy placement_results_select_own on public.placement_results
  for select to authenticated using (user_id = (select auth.uid()));
