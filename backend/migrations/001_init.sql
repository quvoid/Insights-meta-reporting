-- RivalBrief schema. Applied in order by app/db.py; each file runs once.

CREATE TABLE users (
  id          bigserial PRIMARY KEY,
  email       text UNIQUE NOT NULL CHECK (email = lower(email)),
  name        text NOT NULL,
  pw_hash     text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE sessions (
  token       text PRIMARY KEY,               -- sha256 of the cookie value, never the value itself
  user_id     bigint NOT NULL REFERENCES users ON DELETE CASCADE,
  expires_at  timestamptz NOT NULL
);
CREATE INDEX sessions_user ON sessions (user_id);

-- One workspace = one client and the competitors it is compared against.
CREATE TABLE workspaces (
  id          bigserial PRIMARY KEY,
  slug        text UNIQUE NOT NULL,
  name        text NOT NULL,
  category    text NOT NULL DEFAULT 'general',   -- picks the calendar preset
  countries   text[] NOT NULL DEFAULT '{IN}',
  regions     text[] NOT NULL DEFAULT '{}',
  languages   text[] NOT NULL DEFAULT '{}',
  calendar    jsonb NOT NULL DEFAULT '[]',        -- [{date, name}] editable copy of the preset
  sources     text[] NOT NULL DEFAULT '{meta,google,instagram}',
  status      text NOT NULL DEFAULT 'draft'       -- draft | building | ready
              CHECK (status IN ('draft','building','ready')),
  created_by  bigint REFERENCES users,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE members (
  workspace_id bigint NOT NULL REFERENCES workspaces ON DELETE CASCADE,
  user_id      bigint NOT NULL REFERENCES users ON DELETE CASCADE,
  role         text NOT NULL DEFAULT 'editor' CHECK (role IN ('owner','editor','viewer')),
  PRIMARY KEY (workspace_id, user_id)
);

CREATE TABLE brands (
  id            bigserial PRIMARY KEY,
  workspace_id  bigint NOT NULL REFERENCES workspaces ON DELETE CASCADE,
  role          text NOT NULL CHECK (role IN ('client','competitor')),
  name          text NOT NULL,
  slug          text NOT NULL,
  website       text,
  instagram     text,                 -- handle without @
  facebook_page text,                 -- page id or URL; resolved by the Meta collector
  google_names  text[] NOT NULL DEFAULT '{}',  -- advertiser names on Ads Transparency (aliases)
  logo_url      text,
  detected      jsonb NOT NULL DEFAULT '{}',   -- what detection found, kept for audit
  UNIQUE (workspace_id, slug)
);
CREATE UNIQUE INDEX one_client_per_workspace ON brands (workspace_id) WHERE role = 'client';

-- Postgres-backed job queue. Workers claim rows with FOR UPDATE SKIP LOCKED.
CREATE TABLE jobs (
  id            bigserial PRIMARY KEY,
  workspace_id  bigint REFERENCES workspaces ON DELETE CASCADE,
  brand_id      bigint REFERENCES brands ON DELETE CASCADE,
  kind          text NOT NULL,
  status        text NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued','running','done','failed','skipped')),
  attempts      int NOT NULL DEFAULT 0,
  max_attempts  int NOT NULL DEFAULT 3,
  run_after     timestamptz NOT NULL DEFAULT now(),
  payload       jsonb NOT NULL DEFAULT '{}',
  result        jsonb,
  error         text,
  created_at    timestamptz NOT NULL DEFAULT now(),
  started_at    timestamptz,
  finished_at   timestamptz
);
CREATE INDEX jobs_ready ON jobs (run_after, id) WHERE status = 'queued';
CREATE INDEX jobs_ws ON jobs (workspace_id);

-- Raw collected rows per brand and source; the brief builder reads these.
CREATE TABLE observations (
  id          bigserial PRIMARY KEY,
  brand_id    bigint NOT NULL REFERENCES brands ON DELETE CASCADE,
  source      text NOT NULL,          -- meta | google | instagram | shopify
  external_id text NOT NULL,
  seen_at     timestamptz NOT NULL DEFAULT now(),
  data        jsonb NOT NULL,
  UNIQUE (brand_id, source, external_id)
);

-- Built briefs. Findings are generated from numbers; "what we'd do" is written by a strategist,
-- and a brief is only shown to viewers once approved.
CREATE TABLE briefs (
  id           bigserial PRIMARY KEY,
  workspace_id bigint NOT NULL REFERENCES workspaces ON DELETE CASCADE,
  data         jsonb NOT NULL,
  status       text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','approved')),
  approved_by  bigint REFERENCES users,
  created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX briefs_ws ON briefs (workspace_id, id DESC);
