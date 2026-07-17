CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE TABLE blockchain_transactions (
        id uuid NOT NULL,
        tx_hash text NOT NULL,
        currency text NOT NULL,
        from_address text NOT NULL,
        to_address text NOT NULL,
        amount numeric(28,8) NOT NULL,
        confirmations integer NOT NULL,
        is_credited boolean NOT NULL,
        detected_at timestamp with time zone NOT NULL,
        credited_at timestamp with time zone,
        vault_id text,
        user_id text,
        status text NOT NULL,
        error_message text,
        block_number bigint NOT NULL,
        block_timestamp timestamp with time zone NOT NULL,
        contract_address text,
        retry_count integer NOT NULL,
        last_retry_at timestamp with time zone,
        CONSTRAINT "PK_blockchain_transactions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE TABLE credit_audit (
        id uuid NOT NULL,
        transaction_id uuid NOT NULL,
        action text NOT NULL,
        status text NOT NULL,
        details text,
        timestamp timestamp with time zone NOT NULL,
        user_id text,
        vault_id text,
        amount numeric(28,8),
        currency text,
        error_message text,
        processing_time_ms integer NOT NULL,
        notification_channel text,
        notification_sent boolean NOT NULL,
        CONSTRAINT "PK_credit_audit" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE TABLE reconciliation_reports (
        id uuid NOT NULL,
        report_date timestamp with time zone NOT NULL,
        report_type text NOT NULL,
        total_transactions_scanned integer NOT NULL,
        uncredited_transactions_found integer NOT NULL,
        successful_credits integer NOT NULL,
        failed_credits integer NOT NULL,
        total_amount_processed numeric(28,8) NOT NULL,
        report_data text,
        sent_to_email boolean NOT NULL,
        sent_to_dashboard boolean NOT NULL,
        sent_at timestamp with time zone,
        status text NOT NULL,
        CONSTRAINT "PK_reconciliation_reports" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE TABLE vault_balances (
        id uuid NOT NULL,
        vault_id text NOT NULL,
        currency text NOT NULL,
        balance numeric(28,8) NOT NULL,
        pending_credits numeric(28,8) NOT NULL,
        pending_debits numeric(28,8) NOT NULL,
        last_updated timestamp with time zone NOT NULL,
        is_locked boolean NOT NULL,
        lock_reason text,
        version integer NOT NULL,
        CONSTRAINT "PK_vault_balances" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_blockchain_transactions_currency_is_credited" ON blockchain_transactions (currency, is_credited);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_blockchain_transactions_status" ON blockchain_transactions (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_blockchain_transactions_to_address" ON blockchain_transactions (to_address);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_blockchain_transactions_tx_hash" ON blockchain_transactions (tx_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_blockchain_transactions_vault_id" ON blockchain_transactions (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_credit_audit_status_action" ON credit_audit (status, action);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_credit_audit_timestamp" ON credit_audit (timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_credit_audit_transaction_id" ON credit_audit (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_reconciliation_reports_report_date" ON reconciliation_reports (report_date);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE INDEX "IX_reconciliation_reports_report_type" ON reconciliation_reports (report_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    CREATE UNIQUE INDEX "IX_vault_balances_vault_id_currency" ON vault_balances (vault_id, currency);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213442_InitialCreate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214213442_InitialCreate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE TABLE blockchain_transactions (
        id uuid NOT NULL,
        tx_hash text NOT NULL,
        currency text NOT NULL,
        from_address text NOT NULL,
        to_address text NOT NULL,
        amount numeric(28,8) NOT NULL,
        confirmations integer NOT NULL,
        is_credited boolean NOT NULL,
        detected_at timestamp with time zone NOT NULL,
        credited_at timestamp with time zone,
        vault_id text,
        user_id text,
        status text NOT NULL,
        error_message text,
        block_number bigint NOT NULL,
        block_timestamp timestamp with time zone NOT NULL,
        contract_address text,
        retry_count integer NOT NULL,
        last_retry_at timestamp with time zone,
        CONSTRAINT "PK_blockchain_transactions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE TABLE credit_audit (
        id uuid NOT NULL,
        transaction_id uuid NOT NULL,
        action text NOT NULL,
        status text NOT NULL,
        details text,
        timestamp timestamp with time zone NOT NULL,
        user_id text,
        vault_id text,
        amount numeric(28,8),
        currency text,
        error_message text,
        processing_time_ms integer NOT NULL,
        notification_channel text,
        notification_sent boolean NOT NULL,
        CONSTRAINT "PK_credit_audit" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE TABLE reconciliation_reports (
        id uuid NOT NULL,
        report_date timestamp with time zone NOT NULL,
        report_type text NOT NULL,
        total_transactions_scanned integer NOT NULL,
        uncredited_transactions_found integer NOT NULL,
        successful_credits integer NOT NULL,
        failed_credits integer NOT NULL,
        total_amount_processed numeric(28,8) NOT NULL,
        report_data text,
        sent_to_email boolean NOT NULL,
        sent_to_dashboard boolean NOT NULL,
        sent_at timestamp with time zone,
        status text NOT NULL,
        CONSTRAINT "PK_reconciliation_reports" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE TABLE vault_balances (
        id uuid NOT NULL,
        vault_id text NOT NULL,
        currency text NOT NULL,
        balance numeric(28,8) NOT NULL,
        pending_credits numeric(28,8) NOT NULL,
        pending_debits numeric(28,8) NOT NULL,
        last_updated timestamp with time zone NOT NULL,
        is_locked boolean NOT NULL,
        lock_reason text,
        version integer NOT NULL,
        CONSTRAINT "PK_vault_balances" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_blockchain_transactions_currency_is_credited" ON blockchain_transactions (currency, is_credited);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_blockchain_transactions_status" ON blockchain_transactions (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_blockchain_transactions_to_address" ON blockchain_transactions (to_address);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE UNIQUE INDEX "IX_blockchain_transactions_tx_hash" ON blockchain_transactions (tx_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_blockchain_transactions_vault_id" ON blockchain_transactions (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_credit_audit_status_action" ON credit_audit (status, action);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_credit_audit_timestamp" ON credit_audit (timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_credit_audit_transaction_id" ON credit_audit (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_reconciliation_reports_report_date" ON reconciliation_reports (report_date);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE INDEX "IX_reconciliation_reports_report_type" ON reconciliation_reports (report_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    CREATE UNIQUE INDEX "IX_vault_balances_vault_id_currency" ON vault_balances (vault_id, currency);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214613_EFSyncUpdate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214613_EFSyncUpdate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217033749_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217033749_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

