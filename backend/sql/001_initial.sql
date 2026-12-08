CREATE TABLE users (
  id bigserial PRIMARY KEY, email text UNIQUE NOT NULL, name text NOT NULL, password_hash text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE sessions (
  token_hash text PRIMARY KEY, user_id bigint NOT NULL REFERENCES users ON DELETE CASCADE,
  expires_at timestamptz NOT NULL
);
CREATE INDEX sessions_expiry ON sessions (expires_at);
CREATE TABLE request_limits (key text PRIMARY KEY, attempts int NOT NULL, until_at timestamptz NOT NULL);

CREATE TABLE businesses (
  id bigserial PRIMARY KEY, name text NOT NULL, timezone text NOT NULL,
  notifications boolean NOT NULL DEFAULT true, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE members (
  business_id bigint REFERENCES businesses ON DELETE CASCADE,
  user_id bigint REFERENCES users ON DELETE CASCADE,
  role text NOT NULL CHECK (role IN ('owner','editor')), PRIMARY KEY (business_id,user_id)
);
CREATE TABLE media (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  filename text UNIQUE NOT NULL, kind text NOT NULL CHECK (kind IN ('logo','reference','creative')),
  width int NOT NULL, height int NOT NULL, metadata jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(), UNIQUE (business_id,id)
);
CREATE TABLE profiles (
  business_id bigint PRIMARY KEY REFERENCES businesses ON DELETE CASCADE, details jsonb NOT NULL,
  logo_id bigint, reference_id bigint, strategy jsonb NOT NULL DEFAULT '{}',
  FOREIGN KEY (business_id,logo_id) REFERENCES media(business_id,id),
  FOREIGN KEY (business_id,reference_id) REFERENCES media(business_id,id)
);
CREATE TABLE ai_configs (
  business_id bigint PRIMARY KEY REFERENCES businesses ON DELETE CASCADE, settings jsonb NOT NULL,
  next_run_at timestamptz
);
CREATE INDEX ai_due ON ai_configs(next_run_at) WHERE next_run_at IS NOT NULL;
CREATE TABLE accounts (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  platform text NOT NULL CHECK (platform IN ('instagram','linkedin','facebook')), external_id text NOT NULL,
  label text NOT NULL, token text, refresh_token text, expires_at timestamptz, scopes text[] NOT NULL DEFAULT '{}',
  status text NOT NULL DEFAULT 'connected' CHECK (status IN ('connected','expired','disconnected')),
  is_default boolean NOT NULL DEFAULT false, UNIQUE (business_id,platform,external_id),
  UNIQUE (business_id,id)
);
CREATE UNIQUE INDEX account_default ON accounts(business_id,platform) WHERE is_default;
CREATE TABLE oauth_states (
  state_hash text PRIMARY KEY, session_hash text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  provider text NOT NULL, expires_at timestamptz NOT NULL
);
CREATE TABLE oauth_choices (
  id bigserial PRIMARY KEY, session_hash text NOT NULL REFERENCES sessions ON DELETE CASCADE,
  business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  provider text NOT NULL, encrypted text NOT NULL, expires_at timestamptz NOT NULL
);

CREATE TABLE topics (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  title text NOT NULL, category text NOT NULL, fingerprint text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(), UNIQUE (business_id,fingerprint), UNIQUE(business_id,id)
);
CREATE TABLE ideas (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  topic_id bigint NOT NULL, angle text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (business_id,topic_id) REFERENCES topics(business_id,id), UNIQUE(business_id,id)
);
CREATE TABLE posts (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE, idea_id bigint,
  platform text NOT NULL CHECK (platform IN ('instagram','linkedin','facebook')), topic text NOT NULL,
  category text NOT NULL, caption text NOT NULL DEFAULT '', hashtags text[] NOT NULL DEFAULT '{}',
  creative jsonb NOT NULL DEFAULT '{}', media_ids bigint[] NOT NULL DEFAULT '{}',
  account_id bigint, scheduled_at timestamptz, revision int NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'awaiting_approval' CHECK (status IN
    ('generating','draft','awaiting_approval','approved','scheduled','publishing','published','rejected','failed')),
  external_id text, published_at timestamptz, error text, uncertain boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(), deleted_at timestamptz, UNIQUE (business_id,id),
  FOREIGN KEY (business_id,idea_id) REFERENCES ideas(business_id,id),
  FOREIGN KEY (business_id,account_id) REFERENCES accounts(business_id,id)
);
CREATE INDEX posts_business ON posts(business_id,created_at DESC);
CREATE TABLE approvals (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL, post_id bigint NOT NULL, revision int NOT NULL,
  user_id bigint NOT NULL REFERENCES users, decision text NOT NULL CHECK (decision IN ('approve','reject')),
  snapshot_hash text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (business_id,post_id) REFERENCES posts(business_id,id)
);
CREATE INDEX approvals_post ON approvals(post_id,id DESC);
CREATE TABLE publication_jobs (
  post_id bigint PRIMARY KEY, business_id bigint NOT NULL, revision int NOT NULL,
  state text NOT NULL CHECK (state IN ('queued','running','done','failed','cancelled')),
  run_at timestamptz NOT NULL, started_at timestamptz, attempt int NOT NULL DEFAULT 0,
  key text UNIQUE NOT NULL, FOREIGN KEY (business_id,post_id) REFERENCES posts(business_id,id)
);
CREATE INDEX publish_due ON publication_jobs(run_at) WHERE state='queued';
CREATE TABLE publication_logs (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL, post_id bigint NOT NULL, key text NOT NULL,
  attempt int NOT NULL, outcome text NOT NULL, response jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (business_id,post_id) REFERENCES posts(business_id,id)
);
CREATE TABLE metrics (
  business_id bigint NOT NULL, post_id bigint PRIMARY KEY, values jsonb NOT NULL,
  collected_at timestamptz NOT NULL DEFAULT now(), FOREIGN KEY (business_id,post_id) REFERENCES posts(business_id,id)
);
CREATE TABLE generation_jobs (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE, post_id bigint, revision int,
  mode text NOT NULL CHECK (mode IN ('plan','caption','image')), source text NOT NULL DEFAULT 'manual',
  state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','running','done','failed','cancelled')),
  days int NOT NULL DEFAULT 7, count int NOT NULL DEFAULT 5, ready_at timestamptz NOT NULL DEFAULT now(),
  started_at timestamptz, error text, created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (business_id,post_id) REFERENCES posts(business_id,id)
);
CREATE UNIQUE INDEX active_plan ON generation_jobs(business_id) WHERE mode='plan' AND state IN ('queued','running');
CREATE UNIQUE INDEX active_regenerate ON generation_jobs(post_id) WHERE mode IN ('caption','image') AND state IN ('queued','running');
CREATE TABLE notifications (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE, kind text NOT NULL,
  message text NOT NULL, read_at timestamptz, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE audit (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  user_id bigint REFERENCES users, post_id bigint, action text NOT NULL, details jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(), FOREIGN KEY (business_id,post_id) REFERENCES posts(business_id,id)
);
