CREATE TABLE IF NOT EXISTS ambulances (
    id          TEXT PRIMARY KEY,
    status      TEXT NOT NULL DEFAULT 'available'
                CHECK (status IN ('available', 'on_mission', 'at_hospital', 'out_of_service')),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS positions (
    id            BIGSERIAL PRIMARY KEY,
    ambulance_id  TEXT NOT NULL REFERENCES ambulances(id),
    latitude      DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude     DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    speed_kmh     REAL,
    recorded_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_positions_ambulance_time
    ON positions (ambulance_id, recorded_at DESC);