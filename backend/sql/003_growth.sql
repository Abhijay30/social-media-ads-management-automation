-- Paid promotion, comment handling and performance learning.

CREATE TABLE growth_state (
  business_id bigint PRIMARY KEY REFERENCES businesses ON DELETE CASCADE,
  settings jsonb NOT NULL DEFAULT '{}',
  comments_synced_at timestamptz, metrics_synced_at timestamptz,
  ads_synced_at timestamptz, learned_at timestamptz,
  last_error text, paused_until timestamptz
);
INSERT INTO growth_state(business_id) SELECT id FROM businesses ON CONFLICT DO NOTHING;

CREATE TABLE ad_accounts (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  provider text NOT NULL CHECK (provider IN ('meta_ads','google_ads')),
  external_id text NOT NULL, label text NOT NULL, currency text NOT NULL DEFAULT 'INR',
  token text, refresh_token text, expires_at timestamptz,
  details jsonb NOT NULL DEFAULT '{}',
  sandbox boolean NOT NULL DEFAULT false,
  status text NOT NULL DEFAULT 'connected' CHECK (status IN ('connected','expired','disconnected')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (business_id,provider,external_id), UNIQUE (business_id,id)
);

CREATE TABLE ad_campaigns (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  post_id bigint NOT NULL, ad_account_id bigint NOT NULL,
  provider text NOT NULL CHECK (provider IN ('meta_ads','google_ads')),
  name text NOT NULL,
  objective text NOT NULL DEFAULT 'traffic' CHECK (objective IN ('traffic','engagement','search')),
  daily_budget numeric(12,2) NOT NULL CHECK (daily_budget > 0),
  total_budget numeric(12,2) NOT NULL CHECK (total_budget >= daily_budget),
  currency text NOT NULL,
  start_at timestamptz NOT NULL, end_at timestamptz NOT NULL CHECK (end_at > start_at),
  audience jsonb NOT NULL DEFAULT '{}', copy jsonb NOT NULL DEFAULT '{}',
  status text NOT NULL DEFAULT 'generating' CHECK (status IN
    ('generating','awaiting_approval','approved','launching','active','paused','completed','rejected','failed')),
  revision int NOT NULL DEFAULT 1,
  approved_hash text, approved_by bigint REFERENCES users, approved_at timestamptz,
  external jsonb NOT NULL DEFAULT '{}',
  spend numeric(12,2) NOT NULL DEFAULT 0, metrics jsonb NOT NULL DEFAULT '{}', synced_at timestamptz,
  launched_at timestamptz, error text, uncertain boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (business_id,id),
  FOREIGN KEY (business_id,post_id) REFERENCES posts(business_id,id),
  FOREIGN KEY (business_id,ad_account_id) REFERENCES ad_accounts(business_id,id)
);
CREATE INDEX ad_campaigns_business ON ad_campaigns(business_id,created_at DESC);
CREATE INDEX ad_campaigns_work ON ad_campaigns(status) WHERE status IN ('generating','approved','launching','active');

CREATE TABLE comments (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  post_id bigint NOT NULL, platform text NOT NULL CHECK (platform IN ('instagram','linkedin','facebook')),
  external_id text NOT NULL, author text NOT NULL DEFAULT '', author_id text NOT NULL DEFAULT '',
  message text NOT NULL, commented_at timestamptz NOT NULL DEFAULT now(),
  category text CHECK (category IN ('doubt','registration','pricing','complaint','praise','spam','other')),
  sentiment text CHECK (sentiment IN ('positive','neutral','negative')),
  confidence real, summary text NOT NULL DEFAULT '',
  status text NOT NULL DEFAULT 'new' CHECK (status IN
    ('new','awaiting_approval','approved','sending','replied','skipped','hidden','failed')),
  reply text NOT NULL DEFAULT '', auto_replied boolean NOT NULL DEFAULT false,
  reply_external_id text, replied_at timestamptz, error text,
  is_test boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (business_id,platform,external_id), UNIQUE (business_id,id),
  FOREIGN KEY (business_id,post_id) REFERENCES posts(business_id,id)
);
CREATE INDEX comments_business ON comments(business_id,commented_at DESC);
CREATE INDEX comments_work ON comments(status) WHERE status IN ('new','approved');

CREATE TABLE prompt_versions (
  id bigserial PRIMARY KEY, business_id bigint NOT NULL REFERENCES businesses ON DELETE CASCADE,
  guidance text NOT NULL, summary text NOT NULL DEFAULT '',
  insights jsonb NOT NULL DEFAULT '[]', evidence jsonb NOT NULL DEFAULT '{}',
  source text NOT NULL CHECK (source IN ('learning','manual','undo')),
  active boolean NOT NULL DEFAULT false, created_by bigint REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX prompt_active ON prompt_versions(business_id) WHERE active;
