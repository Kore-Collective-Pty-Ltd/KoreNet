CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE TABLE escalation_event_log (
        id bigint GENERATED ALWAYS AS IDENTITY,
        kore_id uuid NOT NULL,
        level integer NOT NULL,
        channel character varying(30) NOT NULL,
        payload jsonb,
        sent_at timestamp with time zone NOT NULL,
        result character varying(20) NOT NULL,
        error character varying(2000),
        reference_id character varying(200),
        duration_ms integer,
        CONSTRAINT "PK_escalation_event_log" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE TABLE payment_visibility_state (
        id bigint GENERATED ALWAYS AS IDENTITY,
        kore_id uuid NOT NULL,
        transfer_id character varying(100),
        rail character varying(20) NOT NULL,
        bank character varying(50) NOT NULL,
        beneficiary_name character varying(200),
        beneficiary_account character varying(50),
        amount numeric(18,2) NOT NULL,
        currency character varying(3) NOT NULL,
        value_date date NOT NULL,
        settlement_status character varying(30) NOT NULL,
        visibility_status character varying(20) NOT NULL,
        evidence_refs jsonb,
        last_event_at timestamp with time zone NOT NULL,
        first_settled_at timestamp with time zone,
        first_credit_confirmed_at timestamp with time zone,
        visibility_confirmed_at timestamp with time zone,
        escalation_level integer NOT NULL,
        next_escalation_at timestamp with time zone,
        confirmed_by character varying(100),
        confirmation_channel character varying(50),
        confirmation_note character varying(1000),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_payment_visibility_state" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_escalation_event_log_channel" ON escalation_event_log (channel);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_escalation_event_log_kore_id" ON escalation_event_log (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_escalation_event_log_kore_id_level" ON escalation_event_log (kore_id, level);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_escalation_event_log_sent_at" ON escalation_event_log (sent_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_payment_visibility_state_created_at" ON payment_visibility_state (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_payment_visibility_state_first_credit_confirmed_at" ON payment_visibility_state (first_credit_confirmed_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_payment_visibility_state_kore_id" ON payment_visibility_state (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_payment_visibility_state_next_escalation_at" ON payment_visibility_state (next_escalation_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_payment_visibility_state_rail_bank" ON payment_visibility_state (rail, bank);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_payment_visibility_state_settlement_status" ON payment_visibility_state (settlement_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_payment_visibility_state_transfer_id" ON payment_visibility_state (transfer_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    CREATE INDEX "IX_payment_visibility_state_visibility_status" ON payment_visibility_state (visibility_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213502_InitialCreate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214213502_InitialCreate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE TABLE escalation_event_log (
        id bigint GENERATED ALWAYS AS IDENTITY,
        kore_id uuid NOT NULL,
        level integer NOT NULL,
        channel character varying(30) NOT NULL,
        payload jsonb,
        sent_at timestamp with time zone NOT NULL,
        result character varying(20) NOT NULL,
        error character varying(2000),
        reference_id character varying(200),
        duration_ms integer,
        CONSTRAINT "PK_escalation_event_log" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE TABLE payment_visibility_state (
        id bigint GENERATED ALWAYS AS IDENTITY,
        kore_id uuid NOT NULL,
        transfer_id character varying(100),
        rail character varying(20) NOT NULL,
        bank character varying(50) NOT NULL,
        beneficiary_name character varying(200),
        beneficiary_account character varying(50),
        amount numeric(18,2) NOT NULL,
        currency character varying(3) NOT NULL,
        value_date date NOT NULL,
        settlement_status character varying(30) NOT NULL,
        visibility_status character varying(20) NOT NULL,
        evidence_refs jsonb,
        last_event_at timestamp with time zone NOT NULL,
        first_settled_at timestamp with time zone,
        first_credit_confirmed_at timestamp with time zone,
        visibility_confirmed_at timestamp with time zone,
        escalation_level integer NOT NULL,
        next_escalation_at timestamp with time zone,
        confirmed_by character varying(100),
        confirmation_channel character varying(50),
        confirmation_note character varying(1000),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_payment_visibility_state" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_escalation_event_log_channel" ON escalation_event_log (channel);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_escalation_event_log_kore_id" ON escalation_event_log (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_escalation_event_log_kore_id_level" ON escalation_event_log (kore_id, level);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_escalation_event_log_sent_at" ON escalation_event_log (sent_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_payment_visibility_state_created_at" ON payment_visibility_state (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_payment_visibility_state_first_credit_confirmed_at" ON payment_visibility_state (first_credit_confirmed_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE UNIQUE INDEX "IX_payment_visibility_state_kore_id" ON payment_visibility_state (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_payment_visibility_state_next_escalation_at" ON payment_visibility_state (next_escalation_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_payment_visibility_state_rail_bank" ON payment_visibility_state (rail, bank);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_payment_visibility_state_settlement_status" ON payment_visibility_state (settlement_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_payment_visibility_state_transfer_id" ON payment_visibility_state (transfer_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    CREATE INDEX "IX_payment_visibility_state_visibility_status" ON payment_visibility_state (visibility_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214933_EFSyncUpdate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214933_EFSyncUpdate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217033828_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217033828_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

