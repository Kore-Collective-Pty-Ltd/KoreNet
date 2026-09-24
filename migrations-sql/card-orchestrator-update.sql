CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE TABLE cards (
        id text NOT NULL,
        user_id character varying(100) NOT NULL,
        masked_pan character varying(50) NOT NULL,
        card_type character varying(50) NOT NULL,
        status character varying(50) NOT NULL,
        currency character varying(10) NOT NULL,
        issued_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        daily_limit numeric NOT NULL,
        monthly_limit numeric NOT NULL,
        transaction_limit numeric NOT NULL,
        max_transactions_per_day integer NOT NULL,
        online_enabled boolean NOT NULL,
        international_enabled boolean NOT NULL,
        contactless_enabled boolean NOT NULL,
        metadata jsonb NOT NULL DEFAULT '{}',
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cards" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE TABLE card_transactions (
        id text NOT NULL,
        card_id character varying(100) NOT NULL,
        timestamp timestamp with time zone NOT NULL,
        transaction_type character varying(50) NOT NULL,
        amount numeric NOT NULL,
        currency character varying(10) NOT NULL,
        merchant_name character varying(200) NOT NULL,
        status character varying(50) NOT NULL,
        auth_code character varying(50),
        decline_reason character varying(500),
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_card_transactions" PRIMARY KEY (id),
        CONSTRAINT "FK_card_transactions_cards_card_id" FOREIGN KEY (card_id) REFERENCES cards (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE INDEX ix_card_transactions_card_id ON card_transactions (card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE INDEX ix_card_transactions_card_timestamp ON card_transactions (card_id, timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE INDEX ix_card_transactions_status ON card_transactions (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE INDEX ix_card_transactions_timestamp ON card_transactions (timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE INDEX ix_cards_card_type ON cards (card_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE INDEX ix_cards_status ON cards (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE INDEX ix_cards_user_id ON cards (user_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    CREATE INDEX ix_cards_user_status ON cards (user_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214213355_InitialCreate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214213355_InitialCreate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE TABLE cards (
        id text NOT NULL,
        user_id character varying(100) NOT NULL,
        masked_pan character varying(50) NOT NULL,
        card_type character varying(50) NOT NULL,
        status character varying(50) NOT NULL,
        currency character varying(10) NOT NULL,
        issued_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        daily_limit numeric NOT NULL,
        monthly_limit numeric NOT NULL,
        transaction_limit numeric NOT NULL,
        max_transactions_per_day integer NOT NULL,
        online_enabled boolean NOT NULL,
        international_enabled boolean NOT NULL,
        contactless_enabled boolean NOT NULL,
        metadata jsonb NOT NULL DEFAULT '{}',
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cards" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE TABLE card_transactions (
        id text NOT NULL,
        card_id character varying(100) NOT NULL,
        timestamp timestamp with time zone NOT NULL,
        transaction_type character varying(50) NOT NULL,
        amount numeric NOT NULL,
        currency character varying(10) NOT NULL,
        merchant_name character varying(200) NOT NULL,
        status character varying(50) NOT NULL,
        auth_code character varying(50),
        decline_reason character varying(500),
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_card_transactions" PRIMARY KEY (id),
        CONSTRAINT "FK_card_transactions_cards_card_id" FOREIGN KEY (card_id) REFERENCES cards (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE INDEX ix_card_transactions_card_id ON card_transactions (card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE INDEX ix_card_transactions_card_timestamp ON card_transactions (card_id, timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE INDEX ix_card_transactions_status ON card_transactions (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE INDEX ix_card_transactions_timestamp ON card_transactions (timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE INDEX ix_cards_card_type ON cards (card_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE INDEX ix_cards_status ON cards (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE INDEX ix_cards_user_id ON cards (user_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    CREATE INDEX ix_cards_user_status ON cards (user_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214911_EFSyncUpdate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214911_EFSyncUpdate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034516_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034516_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

