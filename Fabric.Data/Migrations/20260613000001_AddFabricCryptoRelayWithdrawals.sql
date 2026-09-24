CREATE TABLE IF NOT EXISTS fabric_crypto_relay_withdrawals (
    id uuid NOT NULL,
    idempotency_key character varying(500) NOT NULL,
    tx_hash character varying(255) NULL,
    symbol character varying(20) NOT NULL,
    amount numeric(38,18) NOT NULL,
    destination_address character varying(255) NOT NULL,
    vault_id character varying(100) NULL,
    network character varying(50) NULL,
    status character varying(50) NOT NULL,
    confirmations integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NULL,
    row_version bytea NULL,
    CONSTRAINT "PK_fabric_crypto_relay_withdrawals" PRIMARY KEY (id)
);

CREATE INDEX IF NOT EXISTS "IX_fabric_crypto_relay_withdrawals_created_at"
    ON fabric_crypto_relay_withdrawals (created_at);

CREATE UNIQUE INDEX IF NOT EXISTS "IX_fabric_crypto_relay_withdrawals_idempotency_key"
    ON fabric_crypto_relay_withdrawals (idempotency_key);

CREATE INDEX IF NOT EXISTS "IX_fabric_crypto_relay_withdrawals_tx_hash"
    ON fabric_crypto_relay_withdrawals (tx_hash);
