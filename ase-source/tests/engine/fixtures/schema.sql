CREATE TABLE IF NOT EXISTS deposits (
    id BIGSERIAL PRIMARY KEY,
    sender TEXT NOT NULL,
    amount NUMERIC NOT NULL,
    status TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_deposits_sender ON deposits(sender);
