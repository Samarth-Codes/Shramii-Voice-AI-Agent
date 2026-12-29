-- Each run is an independent copy of the same synthetic booking platform.
CREATE TABLE IF NOT EXISTS technicians (
    id smallint PRIMARY KEY,
    name text NOT NULL
);
CREATE TABLE IF NOT EXISTS customers (
    run text NOT NULL,
    id int NOT NULL,
    name text NOT NULL,
    do_not_call boolean NOT NULL DEFAULT false,
    PRIMARY KEY (run, id)
);
CREATE TABLE IF NOT EXISTS visits (
    run text NOT NULL,
    customer int NOT NULL,
    technician smallint NOT NULL REFERENCES technicians(id),
    day date NOT NULL,
    slot text NOT NULL CHECK (slot IN ('09:00','11:00','14:00','16:00')),
    status text NOT NULL CHECK (status IN ('held','confirmed','cancelled','away')),
    PRIMARY KEY (run, customer),
    FOREIGN KEY (run, customer) REFERENCES customers(run, id)
);
-- Held visits reserve time but never appear on the dispatch list. Released
-- visits remain for history. The index protects even two concurrent writers.
CREATE UNIQUE INDEX IF NOT EXISTS one_active_slot
    ON visits (run, technician, day, slot) WHERE status IN ('held','confirmed');

CREATE TABLE IF NOT EXISTS waiting_list (
    run text NOT NULL,
    customer int NOT NULL,
    position int NOT NULL,
    booked boolean NOT NULL DEFAULT false,
    PRIMARY KEY (run, customer),
    UNIQUE (run, position),
    FOREIGN KEY (run, customer) REFERENCES customers(run, id)
);
CREATE TABLE IF NOT EXISTS call_responses (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run text NOT NULL,
    customer int NOT NULL,
    keypress text,
    reply text NOT NULL,
    outcome text NOT NULL DEFAULT 'pending',
    reason text,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (run, customer) REFERENCES visits(run, customer)
);
-- This short-lived delivery queue lets MongoDB catch up after an outage.
CREATE TABLE IF NOT EXISTS outbox (
    call_id bigint PRIMARY KEY REFERENCES call_responses(id),
    document jsonb NOT NULL
);
CREATE OR REPLACE VIEW final_schedule AS
    SELECT v.run, v.day, t.name AS technician, v.slot, c.name AS customer
    FROM visits v JOIN technicians t ON v.technician=t.id
    JOIN customers c ON (v.run, v.customer)=(c.run,c.id)
    WHERE v.status='confirmed';
