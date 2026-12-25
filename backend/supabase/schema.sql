-- SETU database (Supabase / Postgres).
-- Run once: Supabase dashboard -> SQL Editor -> paste this file -> Run.
-- Row Level Security is ON with no policies, so the public anon key can read
-- or write nothing. Only the backend, holding the service key, can.

create table if not exists students (
  id          uuid primary key,
  code        text unique not null,
  name        text not null,
  language    text not null check (language in ('hi','mr','as')),
  class       int  not null default 11,
  xp          int  not null default 0,
  streak      int  not null default 0,
  last_active date,
  created_at  timestamptz not null default now()
);

create table if not exists term_scores (
  student_id       uuid not null references students(id) on delete cascade,
  term_id          text not null,
  subject_score    real not null,
  english_score    real not null,
  subject_attempts int  not null default 0,
  english_attempts int  not null default 0,
  updated_at       timestamptz not null default now(),
  primary key (student_id, term_id)
);

-- last level each sentence was shown at, so levels keep moving one step at a time after a restart
create table if not exists sentence_levels (
  student_id  uuid not null references students(id) on delete cascade,
  sentence_id text not null,
  level       int  not null check (level between 1 and 6),
  primary key (student_id, sentence_id)
);

create table if not exists answers (
  id          bigint generated always as identity primary key,
  student_id  uuid not null references students(id) on delete cascade,
  client_id   text unique not null,          -- makes offline sync idempotent
  question_id text not null,
  type        text not null check (type in ('subject','english')),
  correct     boolean not null,
  time_ms     int,
  created_at  timestamptz not null default now()
);
create index if not exists answers_student on answers(student_id);

create table if not exists writing_attempts (
  id          bigint generated always as identity primary key,
  student_id  uuid not null references students(id) on delete cascade,
  question_id text not null,
  original    text not null,
  improved    text,
  help_mode   text not null check (help_mode in ('rewrite','hints','score')),
  score       int,
  created_at  timestamptz not null default now()
);

create table if not exists scans (
  id          bigint generated always as identity primary key,
  student_id  uuid not null references students(id) on delete cascade,
  image_url   text,
  status      text not null,
  result_json jsonb,
  created_at  timestamptz not null default now()
);

create table if not exists events (
  id          bigint generated always as identity primary key,
  student_id  uuid not null references students(id) on delete cascade,
  kind        text not null,                 -- read, view, tap_easier, audio, explain
  sentence_id text not null,
  level       int,
  created_at  timestamptz not null default now()
);
create index if not exists events_student on events(student_id);

-- cached Gemini results (explanations, writing feedback, scans), keyed by a hash of the input
create table if not exists ai_cache (
  key        text primary key,
  value      jsonb not null,
  created_at timestamptz not null default now()
);

alter table students         enable row level security;
alter table term_scores      enable row level security;
alter table sentence_levels  enable row level security;
alter table answers          enable row level security;
alter table writing_attempts enable row level security;
alter table scans            enable row level security;
alter table events           enable row level security;
alter table ai_cache         enable row level security;

-- private bucket for scanned page photos
insert into storage.buckets (id, name, public) values ('scans', 'scans', false)
on conflict (id) do nothing;

-- let the backend (service_role) use these tables, even if automatic API access is off
grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
