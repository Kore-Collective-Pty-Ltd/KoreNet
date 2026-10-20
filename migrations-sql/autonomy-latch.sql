-- Autonomy latch: the single value every autonomous function reads before acting.
--
-- One row, forever. The CHECK on id and the trigger below make that structural
-- rather than a convention, because a second row would mean two answers to
-- "may autonomous work run right now", which is the condition this closes.
--
-- Transition rules (DISARMED -> ARMED -> ACTIVATED -> DISARMED) are enforced in
-- the database as well as in application code. Enforcing them only in the
-- application leaves sqlcmd, an ORM, or an ops script able to disarm a latch while
-- autonomous work is running -- which is precisely how the existing kill switch
-- came to disagree with its own deployment.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'kore_control')
    EXEC (N'CREATE SCHEMA kore_control');

IF OBJECT_ID(N'kore_control.autonomy_latch', 'U') IS NULL
CREATE TABLE kore_control.autonomy_latch (
    id              smallint        PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    [state]         nvarchar(20)    NOT NULL CHECK ([state] IN ('DISARMED', 'ARMED', 'ACTIVATED')),
    changed_at_utc  datetimeoffset  NOT NULL DEFAULT sysdatetimeoffset(),
    changed_by      nvarchar(200)   NOT NULL,
    reason          nvarchar(max)
);
GO

CREATE OR ALTER TRIGGER kore_control.trg_autonomy_latch_transition
    ON kore_control.autonomy_latch AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d ON i.id = d.id
        WHERE i.[state] <> d.[state]
          AND NOT (d.[state] = 'DISARMED'  AND i.[state] = 'ARMED')
          AND NOT (d.[state] = 'ARMED'     AND i.[state] = 'ACTIVATED')
          AND NOT (d.[state] = 'ACTIVATED' AND i.[state] = 'DISARMED'))
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50010, 'autonomy_latch: state transition is not permitted', 1;
    END;
    UPDATE l SET changed_at_utc = sysdatetimeoffset()
    FROM kore_control.autonomy_latch l
    JOIN inserted i ON l.id = i.id
    JOIN deleted d ON i.id = d.id
    WHERE i.[state] <> d.[state]
      AND i.changed_at_utc = d.changed_at_utc;
END;
GO

-- Deleting the row would make every reader fail closed, but silently: seed it and
-- refuse deletion so the latch cannot be removed instead of activated.
CREATE OR ALTER TRIGGER kore_control.trg_autonomy_latch_no_delete
    ON kore_control.autonomy_latch AFTER DELETE
AS
BEGIN
    SET NOCOUNT ON;
    ROLLBACK TRANSACTION;
    THROW 50011, 'autonomy_latch row cannot be deleted; activate the latch instead', 1;
END;
GO

-- Seeds DISARMED: autonomy is off until deliberately enabled. Never seed ARMED.
IF NOT EXISTS (SELECT 1 FROM kore_control.autonomy_latch WHERE id = 1)
INSERT INTO kore_control.autonomy_latch (id, [state], changed_by, reason)
VALUES (1, 'DISARMED', 'migration', 'initial provisioning');
