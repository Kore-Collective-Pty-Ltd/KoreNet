--


DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'pgcrypto') THEN
        CREATE EXTENSION IF NOT EXISTS "pgcrypto";
    END IF;
END
$$;

CREATE OR REPLACE FUNCTION generate_uetr_32()
RETURNS VARCHAR(32)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN REPLACE(gen_random_uuid()::text, '-', '');
END;
$$;

CREATE OR REPLACE FUNCTION validate_uetr(uetr_value VARCHAR)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN uetr_value ~ '^[0-9a-fA-F]{32}$';
END;
$$;




DELIMITER //

CREATE FUNCTION IF NOT EXISTS generate_uetr_32_mysql()
RETURNS VARCHAR(32)
DETERMINISTIC
BEGIN
    RETURN REPLACE(UUID(), '-', '');
END//

CREATE FUNCTION IF NOT EXISTS validate_uetr_mysql(uetr_value VARCHAR(32))
RETURNS BOOLEAN
DETERMINISTIC
BEGIN
    RETURN uetr_value REGEXP '^[0-9a-fA-F]{32}$';
END//

DELIMITER ;




IF OBJECT_ID('dbo.generate_uetr_32', 'FN') IS NOT NULL
    DROP FUNCTION dbo.generate_uetr_32;
GO

CREATE FUNCTION dbo.generate_uetr_32()
RETURNS VARCHAR(32)
AS
BEGIN
    RETURN REPLACE(CAST(NEWID() AS VARCHAR(36)), '-', '');
END;
GO

IF OBJECT_ID('dbo.validate_uetr', 'FN') IS NOT NULL
    DROP FUNCTION dbo.validate_uetr;
GO

CREATE FUNCTION dbo.validate_uetr(@uetr_value VARCHAR(32))
RETURNS BIT
AS
BEGIN
    DECLARE @is_valid BIT = 0;
    
    IF LEN(@uetr_value) = 32 
        AND @uetr_value NOT LIKE '%[^0-9a-fA-F]%'
    BEGIN
        SET @is_valid = 1;
    END
    
    RETURN @is_valid;
END;
GO




CREATE TABLE IF NOT EXISTS uetr_registry (
    id SERIAL PRIMARY KEY,
    uetr VARCHAR(32) NOT NULL UNIQUE,
    transaction_id VARCHAR(100),
    kore_id VARCHAR(34),
    message_type VARCHAR(10),
    amount DECIMAL(18,2),
    currency CHAR(3),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    metadata JSONB
);

CREATE INDEX IF NOT EXISTS idx_uetr_registry_uetr ON uetr_registry(uetr);
CREATE INDEX IF NOT EXISTS idx_uetr_registry_transaction_id ON uetr_registry(transaction_id);
CREATE INDEX IF NOT EXISTS idx_uetr_registry_kore_id ON uetr_registry(kore_id);
CREATE INDEX IF NOT EXISTS idx_uetr_registry_created_at ON uetr_registry(created_at);



CREATE OR REPLACE PROCEDURE register_uetr(
    p_transaction_id VARCHAR(100),
    p_kore_id VARCHAR(34),
    p_message_type VARCHAR(10),
    p_amount DECIMAL(18,2),
    p_currency CHAR(3),
    p_created_by VARCHAR(100),
    p_metadata JSONB DEFAULT NULL,
    OUT p_uetr VARCHAR(32)
)
LANGUAGE plpgsql
AS $$
BEGIN
    p_uetr := generate_uetr_32();
    
    INSERT INTO uetr_registry (
        uetr,
        transaction_id,
        kore_id,
        message_type,
        amount,
        currency,
        created_by,
        metadata
    ) VALUES (
        p_uetr,
        p_transaction_id,
        p_kore_id,
        p_message_type,
        p_amount,
        p_currency,
        p_created_by,
        p_metadata
    );
END;
$$;
