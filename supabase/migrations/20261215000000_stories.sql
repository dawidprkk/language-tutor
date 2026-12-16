-- Generated stories with their quiz questions and a cache of word translations.
-- The API writes this table as the owner; students may only read their own rows.
-- Language codes must match core/src/tutor_core/languages.py.
-- sessions.story_id and guesses.story_id store the story id as text, so no foreign key.

create table public.stories (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  target_language text not null check (target_language in ('en', 'de', 'es', 'pt-BR', 'pl')),
  level text not null check (level in ('A0', 'A1', 'A2', 'B1', 'B2', 'C1')),
  title text not null,
  body text not null,
  questions jsonb not null default '[]',
  -- lemma -> translation in the student's native language
  translations jsonb not null default '{}',
  new_word_ratio numeric,
  created_at timestamptz not null default now()
);

create index stories_user_id_created_at_idx on public.stories (user_id, created_at);

alter table public.stories enable row level security;

-- Local Supabase grants anon access to new tables by default; hosted does not.
-- Make both behave the same.
revoke all on public.stories from anon;

grant select on public.stories to authenticated;

create policy stories_select_own on public.stories
  for select to authenticated using (user_id = (select auth.uid()));
