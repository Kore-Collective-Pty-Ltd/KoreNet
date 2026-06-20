ALTER TABLE blockchain_transactions 
DROP COLUMN IF EXISTS updated_at;

ALTER TABLE blockchain_transactions 
ADD COLUMN IF NOT EXISTS is_credited BOOLEAN DEFAULT false,
ADD COLUMN IF NOT EXISTS block_number BIGINT DEFAULT 0,
ADD COLUMN IF NOT EXISTS block_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
ADD COLUMN IF NOT EXISTS contract_address VARCHAR(255),
ADD COLUMN IF NOT EXISTS last_retry_at TIMESTAMP;

UPDATE blockchain_transactions SET status = 'PENDING' WHERE status = 'pending';
UPDATE blockchain_transactions SET status = 'CONFIRMED' WHERE status = 'confirmed';
UPDATE blockchain_transactions SET status = 'CREDITED' WHERE status = 'credited';
UPDATE blockchain_transactions SET status = 'FAILED' WHERE status = 'failed';
