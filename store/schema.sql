CREATE TABLE IF NOT EXISTS recordings (
    id          bigserial PRIMARY KEY,
    name        text NOT NULL UNIQUE,
    target      text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS requests (
    id            bigserial PRIMARY KEY,
    recording_id  bigint NOT NULL REFERENCES recordings(id) ON DELETE CASCADE,
    session       text NOT NULL,
    seq           int NOT NULL,
    method        text NOT NULL,
    url           text NOT NULL,
    headers       jsonb NOT NULL DEFAULT '{}',
    body          bytea NOT NULL DEFAULT '',
    status        int NOT NULL,
    resp_headers  jsonb NOT NULL DEFAULT '{}',
    resp_body     bytea NOT NULL DEFAULT '',
    duration_ms   double precision NOT NULL DEFAULT 0,
    recorded_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (recording_id, session, seq)
);

CREATE TABLE IF NOT EXISTS runs (
    id            bigserial PRIMARY KEY,
    recording_id  bigint NOT NULL REFERENCES recordings(id) ON DELETE CASCADE,
    label         text NOT NULL DEFAULT '',
    sides         text[] NOT NULL,
    baseline_run  bigint REFERENCES runs(id),
    status        text NOT NULL DEFAULT 'running',
    summary       jsonb,
    created_at    timestamptz NOT NULL DEFAULT now(),
    finished_at   timestamptz
);

CREATE TABLE IF NOT EXISTS replays (
    run_id       bigint NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    request_id   bigint NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    side         text NOT NULL,
    status       int NOT NULL DEFAULT 0,
    headers      jsonb NOT NULL DEFAULT '{}',
    body         bytea NOT NULL DEFAULT '',
    duration_ms  double precision NOT NULL DEFAULT 0,
    error        text NOT NULL DEFAULT '',
    PRIMARY KEY (run_id, request_id, side)
);

CREATE TABLE IF NOT EXISTS results (
    run_id      bigint NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    request_id  bigint NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    endpoint    text NOT NULL,
    grp         text NOT NULL,
    verdict     text NOT NULL,
    diffs       jsonb NOT NULL DEFAULT '[]',
    PRIMARY KEY (run_id, request_id)
);

CREATE INDEX IF NOT EXISTS results_run_endpoint ON results (run_id, endpoint);

-- calls the old service made to outside APIs, answered from here on replay
CREATE TABLE IF NOT EXISTS dep_calls (
    id            bigserial PRIMARY KEY,
    recording_id  bigint NOT NULL REFERENCES recordings(id) ON DELETE CASCADE,
    dep           text NOT NULL,
    method        text NOT NULL,
    url           text NOT NULL,
    body          bytea NOT NULL DEFAULT '',
    status        int NOT NULL,
    resp_headers  jsonb NOT NULL DEFAULT '{}',
    resp_body     bytea NOT NULL DEFAULT ''
);
