-- Character names of a story. They are not vocabulary words.
alter table public.stories add column names jsonb not null default '[]';
