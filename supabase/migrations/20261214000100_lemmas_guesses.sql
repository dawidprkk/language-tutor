-- Lemmas (per language) and each student's guesses of a word's meaning.
-- Language codes must match core/src/tutor_core/languages.py.

create table public.lemmas (
  id bigint generated always as identity primary key,
  language text not null check (language in ('en', 'de', 'es', 'pt-BR', 'pl')),
  lemma text not null,
  part_of_speech text,
  unique (language, lemma)
);

create table public.guesses (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  lemma_id bigint not null references public.lemmas (id),
  story_id text not null,
  token_index int not null,
  guess text not null,
  verdict text not null check (verdict in ('right', 'close', 'wrong')),
  explanation text,
  created_at timestamptz not null default now()
);

create index guesses_user_id_idx on public.guesses (user_id);
create index guesses_lemma_id_idx on public.guesses (lemma_id);

alter table public.lemmas enable row level security;
alter table public.guesses enable row level security;

-- Local Supabase grants anon access to new tables by default; hosted does not.
-- Make both behave the same.
revoke all on public.lemmas, public.guesses from anon;

grant select on public.lemmas to authenticated;
grant select, insert on public.guesses to authenticated;

create policy lemmas_select_all on public.lemmas
  for select to authenticated using (true);

create policy guesses_select_own on public.guesses
  for select to authenticated using (user_id = (select auth.uid()));
create policy guesses_insert_own on public.guesses
  for insert to authenticated with check (user_id = (select auth.uid()));
