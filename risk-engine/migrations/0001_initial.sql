-- Historique du moteur de risque. Aucune donnée personnelle en clair :
-- comptes, adresses et appareils sont des pseudonymes HMAC-SHA256 (voir risk_engine/pseudonym.py).

CREATE TABLE login_events (
    id            bigserial PRIMARY KEY,
    occurred_at   timestamptz NOT NULL,
    outcome       text NOT NULL CHECK (outcome IN ('success', 'failure')),
    account_hash  text,
    ip_hash       text,
    country       text,
    lat           double precision,
    lon           double precision,
    browser       text NOT NULL,
    os            text NOT NULL
);

CREATE INDEX login_events_account_time ON login_events (account_hash, occurred_at DESC)
    WHERE account_hash IS NOT NULL;
CREATE INDEX login_events_ip_time ON login_events (ip_hash, occurred_at DESC)
    WHERE ip_hash IS NOT NULL;

CREATE TABLE devices (
    account_hash  text NOT NULL,
    device_hash   text NOT NULL,
    first_seen    timestamptz NOT NULL,
    last_seen     timestamptz NOT NULL,
    revoked       boolean NOT NULL DEFAULT false,
    PRIMARY KEY (account_hash, device_hash)
);

CREATE TABLE decisions (
    id             bigserial PRIMARY KEY,
    decided_at     timestamptz NOT NULL,
    account_hash   text,
    level          text NOT NULL CHECK (level IN ('low', 'moderate', 'high', 'critical')),
    score          integer NOT NULL CHECK (score BETWEEN 0 AND 100),
    cold_start     boolean NOT NULL,
    policy_version text NOT NULL,
    signals        jsonb NOT NULL
);

CREATE INDEX decisions_time ON decisions (decided_at);
