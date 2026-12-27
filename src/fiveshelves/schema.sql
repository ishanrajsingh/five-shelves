CREATE TABLE IF NOT EXISTS shops (
    id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS items (
    id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL UNIQUE
);
-- One item in one shop.
CREATE TABLE IF NOT EXISTS shelves (
    id      integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shop_id integer NOT NULL REFERENCES shops,
    item_id integer NOT NULL REFERENCES items,
    UNIQUE (shop_id, item_id)
);
-- Hours with no row had no sales. The key starts with the day because lists read whole days.
CREATE TABLE IF NOT EXISTS sales (
    day      date     NOT NULL,
    shelf_id integer  NOT NULL REFERENCES shelves,
    hour     smallint NOT NULL CHECK (hour BETWEEN 0 AND 23),
    quantity real     NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (day, shelf_id, hour)
);
-- Every model ever tried, live or not. The model itself is not stored: training is repeatable, so
-- it is rebuilt from the answers given up to made_at.
CREATE TABLE IF NOT EXISTS models (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    made_at    timestamptz NOT NULL DEFAULT clock_timestamp(),
    day        date    NOT NULL,
    answers    integer NOT NULL,
    new_score  real    NOT NULL,
    live_score real    NOT NULL,
    live       boolean NOT NULL
);
-- The shelves staff were asked to check, what the tool knew then, and what staff found.
CREATE TABLE IF NOT EXISTS checks (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    day         date     NOT NULL,
    hour        smallint NOT NULL,
    shelf_id    integer  NOT NULL REFERENCES shelves,
    place       smallint NOT NULL,
    model_id    integer  REFERENCES models,
    chance      real     NOT NULL,
    clues       real[]   NOT NULL,
    reason      text     NOT NULL,
    empty       boolean,
    answered_at timestamptz,
    UNIQUE (day, shelf_id),
    CHECK ((empty IS NULL) = (answered_at IS NULL))
);
CREATE INDEX IF NOT EXISTS checks_shelf ON checks (shelf_id, day);
CREATE TABLE IF NOT EXISTS users (
    code_hash bytea PRIMARY KEY,
    role      text NOT NULL CHECK (role IN ('staff', 'manager', 'viewer')),
    shop_id   integer REFERENCES shops,
    CHECK ((role = 'staff') = (shop_id IS NOT NULL))
);
