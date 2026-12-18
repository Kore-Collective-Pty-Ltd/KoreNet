
SELECT generate_uetr_32() AS uetr_32;

SELECT generate_uetr_32() AS uetr_1
UNION ALL
SELECT generate_uetr_32() AS uetr_2
UNION ALL
SELECT generate_uetr_32() AS uetr_3
UNION ALL
SELECT generate_uetr_32() AS uetr_4
UNION ALL
SELECT generate_uetr_32() AS uetr_5;

SELECT 
    '550e8400e29b41d4a716446655440000' AS test_uetr,
    validate_uetr('550e8400e29b41d4a716446655440000') AS is_valid;

SELECT 
    'invalid-uetr' AS test_uetr,
    validate_uetr('invalid-uetr') AS is_valid
UNION ALL
SELECT 
    '550e8400-e29b-41d4-a716-446655440000' AS test_uetr,
    validate_uetr('550e8400-e29b-41d4-a716-446655440000') AS is_valid
UNION ALL
SELECT 
    '550e8400e29b41d4a71644665544' AS test_uetr,
    validate_uetr('550e8400e29b41d4a71644665544') AS is_valid;

SELECT 
    generate_uetr_32() AS uetr,
    LENGTH(generate_uetr_32()) AS uetr_length;

SELECT 
    generate_uetr_32() AS uetr,
    LENGTH(generate_uetr_32()) AS length,
    validate_uetr(generate_uetr_32()) AS is_valid
FROM generate_series(1, 10);

DO $$
DECLARE
    v_uetr VARCHAR(32);
BEGIN
    CALL register_uetr(
        'TEST-TXN-001',
        '241024VT/01000000-0001-0001-0001-000000000001',
        'MT103',
        1000000.00,
        'USD',
        'test_user',
        '{"test": true}'::jsonb,
        v_uetr
    );
    
    RAISE NOTICE 'Generated UETR: %', v_uetr;
END;
$$;

SELECT * FROM uetr_registry WHERE transaction_id = 'TEST-TXN-001';

DELETE FROM uetr_registry WHERE transaction_id = 'TEST-TXN-001';
