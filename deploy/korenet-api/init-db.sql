-- KoreNet PostgreSQL initialization script
-- Creates per-module databases for local development

-- Fabric DB is created by POSTGRES_DB env var (korenet_fabric)

-- Per-module databases
CREATE DATABASE korenet_persistence;
CREATE DATABASE korenet_onboarding;
CREATE DATABASE korenet_topology;
CREATE DATABASE korenet_swift;
CREATE DATABASE korenet_monitoring;
CREATE DATABASE korenet_fx;
CREATE DATABASE korenet_auth;
CREATE DATABASE korenet_repair;
CREATE DATABASE korenet_webhooks;
CREATE DATABASE korenet_tenants;
CREATE DATABASE korenet_audit;
CREATE DATABASE korenet_scheduler;
CREATE DATABASE korenet_compliance_reports;
CREATE DATABASE korenet_batch;
CREATE DATABASE korenet_grpc;
CREATE DATABASE korenet_rate_limiter;
CREATE DATABASE korenet_pipeline;
CREATE DATABASE korenet_grpc_client;
CREATE DATABASE korenet_vault;
CREATE DATABASE korenet_settlements;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE korenet_persistence TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_onboarding TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_topology TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_swift TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_monitoring TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_fx TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_auth TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_repair TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_webhooks TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_tenants TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_audit TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_scheduler TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_compliance_reports TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_batch TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_grpc TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_rate_limiter TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_pipeline TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_grpc_client TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_vault TO korenet;
GRANT ALL PRIVILEGES ON DATABASE korenet_settlements TO korenet;
