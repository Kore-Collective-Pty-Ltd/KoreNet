-- Autonomy latch: the single value every autonomous function reads before acting.
--
-- One row, forever. The CHECK on id and the trigger below make that structural
-- rather than a convention, because a second row would mean two answers to
-- "may autonomous work run right now", which is the condition this closes.
--
-- Transition rules (DISARMED -> ARMED -> ACTIVATED -> DISARMED) are enforced in
-- the database as well as in application code. Enforcing them only in the
-- application leaves psql, an ORM, or an ops script able to disarm a latch while
-- autonomous work is running -- which is precisely how the existing kill switch
-- came to disagree with its own deployment.

CREATE SCHEMA IF NOT EXISTS kore_control;

CREATE TABLE IF NOT EXISTS kore_control.autonomy_latch (
    id              smallint    PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    state           text        NOT NULL CHECK (state IN ('DISARMED', 'ARMED', 'ACTIVATED')),
    changed_at_utc  timestamptz NOT NULL DEFAULT now(),
    changed_by      text        NOT NULL,
    reason          text
);

CREATE OR REPLACE FUNCTION kore_control.enforce_latch_transition()
RETURNS trigger AS $$
BEGIN
    IF OLD.state = NEW.state THEN
        RETURN NEW;
    END IF;

    -- ARMED -> DISARMED is absent on purpose: no disarming while autonomy runs.
    IF (OLD.state, NEW.state) NOT IN (
        ('DISARMED', 'ARMED'),
        ('ARMED', 'ACTIVATED'),
        ('ACTIVATED', 'DISARMED')
    ) THEN
        RAISE EXCEPTION
            'autonomy_latch: % -> % is not a permitted transition', OLD.state, NEW.state
            USING ERRCODE = 'check_violation';
    END IF;

    NEW.changed_at_utc := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_autonomy_latch_transition ON kore_control.autonomy_latch;
CREATE TRIGGER trg_autonomy_latch_transition
    BEFORE UPDATE ON kore_control.autonomy_latch
    FOR EACH ROW EXECUTE FUNCTION kore_control.enforce_latch_transition();

-- Deleting the row would make every reader fail closed, but silently: seed it and
-- refuse deletion so the latch cannot be removed instead of activated.
CREATE OR REPLACE FUNCTION kore_control.refuse_latch_delete()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'autonomy_latch row cannot be deleted; activate the latch instead'
        USING ERRCODE = 'check_violation';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_autonomy_latch_no_delete ON kore_control.autonomy_latch;
CREATE TRIGGER trg_autonomy_latch_no_delete
    BEFORE DELETE ON kore_control.autonomy_latch
    FOR EACH ROW EXECUTE FUNCTION kore_control.refuse_latch_delete();

-- Seeds DISARMED: autonomy is off until deliberately enabled. Never seed ARMED.
INSERT INTO kore_control.autonomy_latch (id, state, changed_by, reason)
VALUES (1, 'DISARMED', 'migration', 'initial provisioning')
ON CONFLICT (id) DO NOTHING;
