SELECT * FROM korenet_recon.v_recon_latest_by_bank LIMIT 50;
SELECT bank_bic, severity, anomaly_type, count(*) FROM korenet_recon.v_anomalies_open GROUP BY 1,2,3 ORDER BY 1,2,3;
EXPLAIN ANALYZE SELECT * FROM korenet_recon.validate_double_entry('ABCDZAJJ', now()-interval '30 days', now());
