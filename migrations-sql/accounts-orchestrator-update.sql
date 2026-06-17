CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE TABLE bank_case_locks (
        bank_case_id character varying(36) NOT NULL,
        worker_id character varying(255) NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        acquired_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_bank_case_locks" PRIMARY KEY (bank_case_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE TABLE bank_cases (
        id character varying(36) NOT NULL,
        bank_name character varying(255) NOT NULL,
        bic character varying(11) NOT NULL,
        connector_name character varying(255) NOT NULL,
        state character varying(100) NOT NULL,
        current_phase character varying(100) NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        error_message text,
        hold_reason text,
        human_ack_received boolean NOT NULL,
        human_ack_by character varying(255),
        human_ack_at timestamp with time zone,
        idempotency_key character varying(255),
        lick_signature text,
        payload_json jsonb NOT NULL DEFAULT '{}',
        CONSTRAINT "PK_bank_cases" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_case_locks_expires_at" ON bank_case_locks (expires_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_case_locks_worker_id" ON bank_case_locks (worker_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_bank_name" ON bank_cases (bank_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_bank_name_state" ON bank_cases (bank_name, state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_bic" ON bank_cases (bic);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_created_at" ON bank_cases (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_current_phase" ON bank_cases (current_phase);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_human_ack_received" ON bank_cases (human_ack_received);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_bank_cases_idempotency_key" ON bank_cases (idempotency_key) WHERE idempotency_key IS NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_state" ON bank_cases (state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_state_current_phase" ON bank_cases (state, current_phase);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    CREATE INDEX "IX_bank_cases_updated_at" ON bank_cases (updated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213414_InitialCreate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214213414_InitialCreate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE TABLE bank_case_locks (
        bank_case_id character varying(36) NOT NULL,
        worker_id character varying(255) NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        acquired_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_bank_case_locks" PRIMARY KEY (bank_case_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE TABLE bank_cases (
        id character varying(36) NOT NULL,
        bank_name character varying(255) NOT NULL,
        bic character varying(11) NOT NULL,
        connector_name character varying(255) NOT NULL,
        state character varying(100) NOT NULL,
        current_phase character varying(100) NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        error_message text,
        hold_reason text,
        human_ack_received boolean NOT NULL,
        human_ack_by character varying(255),
        human_ack_at timestamp with time zone,
        idempotency_key character varying(255),
        lick_signature text,
        payload_json jsonb NOT NULL DEFAULT '{}',
        CONSTRAINT "PK_bank_cases" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_case_locks_expires_at" ON bank_case_locks (expires_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_case_locks_worker_id" ON bank_case_locks (worker_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_bank_name" ON bank_cases (bank_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_bank_name_state" ON bank_cases (bank_name, state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_bic" ON bank_cases (bic);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_created_at" ON bank_cases (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_current_phase" ON bank_cases (current_phase);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_human_ack_received" ON bank_cases (human_ack_received);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE UNIQUE INDEX "IX_bank_cases_idempotency_key" ON bank_cases (idempotency_key) WHERE idempotency_key IS NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_state" ON bank_cases (state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_state_current_phase" ON bank_cases (state, current_phase);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    CREATE INDEX "IX_bank_cases_updated_at" ON bank_cases (updated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214901_EFSyncUpdate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214901_EFSyncUpdate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034455_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034455_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

