-- Study sessions, every exposure to a lemma, and per-word schedule state.
-- The API writes these tables as the owner; students may only read their own rows.
-- Language codes must match core/src/tutor_core/languages.py.

create table public.sessions (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  target_language text not null check (target_language in ('en', 'de', 'es', 'pt-BR', 'pl')),
  number int not null,
  mode text not null check (mode in ('lesson', 'conversation')),
  story_id text,
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  unique (user_id, target_language, number)
);

create table public.exposures (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  lemma_id bigint not null references public.lemmas (id),
  session_id bigint not null references public.sessions (id) on delete cascade,
  type text not null check (type in ('seen', 'heard', 'guessed', 'quiz', 'produced')),
  correct boolean,
  at timestamptz not null default now()
);

create table public.word_state (
  user_id uuid not null references auth.users (id) on delete cascade,
  lemma_id bigint not null references public.lemmas (id),
  weighted_exposures numeric not null default 0,
  stability int not null default 0,
  due_session int,
  status text not null check (status in ('new', 'learning', 'known')),
  updated_at timestamptz not null default now(),
  primary key (user_id, lemma_id)
);

-- sessions.user_id is covered by the unique index; word_state.user_id by the primary key.
create index exposures_user_id_idx on public.exposures (user_id);
create index exposures_lemma_id_idx on public.exposures (lemma_id);
create index exposures_session_id_idx on public.exposures (session_id);
create index word_state_lemma_id_idx on public.word_state (lemma_id);

alter table public.sessions enable row level security;
alter table public.exposures enable row level security;
alter table public.word_state enable row level security;

-- Local Supabase grants anon access to new tables by default; hosted does not.
-- Make both behave the same.
revoke all on public.sessions, public.exposures, public.word_state from anon;

grant select on public.sessions, public.exposures, public.word_state to authenticated;

create policy sessions_select_own on public.sessions
  for select to authenticated using (user_id = (select auth.uid()));
create policy exposures_select_own on public.exposures
  for select to authenticated using (user_id = (select auth.uid()));
create policy word_state_select_own on public.word_state
  for select to authenticated using (user_id = (select auth.uid()));
