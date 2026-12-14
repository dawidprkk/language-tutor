-- Profiles (one per user) and enrollments (one per user and target language).
-- Language codes must match core/src/tutor_core/languages.py,
-- levels must match core/src/tutor_core/levels.py.

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  native_language text check (native_language in ('en', 'de', 'es', 'pt-BR', 'pl')),
  created_at timestamptz not null default now()
);

create table public.enrollments (
  user_id uuid not null references auth.users (id) on delete cascade,
  target_language text not null check (target_language in ('en', 'de', 'es', 'pt-BR', 'pl')),
  level text not null check (level in ('A0', 'A1', 'A2', 'B1', 'B2', 'C1')),
  level_source text not null check (level_source in ('test', 'manual')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (user_id, target_language)
);

alter table public.profiles enable row level security;
alter table public.enrollments enable row level security;

-- Local Supabase grants anon access to new tables by default; hosted does not.
-- Make both behave the same.
revoke all on public.profiles, public.enrollments from anon;

grant select, insert, update on public.profiles to authenticated;
grant select, insert, update on public.enrollments to authenticated;

create policy profiles_select_own on public.profiles
  for select to authenticated using (id = (select auth.uid()));
create policy profiles_insert_own on public.profiles
  for insert to authenticated with check (id = (select auth.uid()));
create policy profiles_update_own on public.profiles
  for update to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));

create policy enrollments_select_own on public.enrollments
  for select to authenticated using (user_id = (select auth.uid()));
create policy enrollments_insert_own on public.enrollments
  for insert to authenticated with check (user_id = (select auth.uid()));
create policy enrollments_update_own on public.enrollments
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
