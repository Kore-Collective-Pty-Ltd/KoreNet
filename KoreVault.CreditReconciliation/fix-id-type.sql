ALTER TABLE blockchain_transactions 
DROP CONSTRAINT blockchain_transactions_pkey CASCADE;

ALTER TABLE blockchain_transactions 
ALTER COLUMN id TYPE UUID USING gen_random_uuid(),
ALTER COLUMN id SET DEFAULT gen_random_uuid();

ALTER TABLE blockchain_transactions 
ADD PRIMARY KEY (id);

CREATE UNIQUE INDEX IF NOT EXISTS blockchain_transactions_tx_hash_key ON blockchain_transactions(tx_hash);
CREATE INDEX IF NOT EXISTS idx_blockchain_currency ON blockchain_transactions(currency);
CREATE INDEX IF NOT EXISTS idx_blockchain_detected_at ON blockchain_transactions(detected_at);
CREATE INDEX IF NOT EXISTS idx_blockchain_status ON blockchain_transactions(status);
CREATE INDEX IF NOT EXISTS idx_blockchain_tx_hash ON blockchain_transactions(tx_hash);
CREATE INDEX IF NOT EXISTS idx_blockchain_user_id ON blockchain_transactions(user_id);
